#![windows_subsystem = "windows"]

use std::{process::{Child, Command, Stdio},io::{BufRead, BufReader, Write},sync::Mutex, os::windows::process::CommandExt};
use serde_json::Value;
use tauri::ipc::Channel;

struct Worker(Mutex<Option<Child>>);

fn exchange(worker: &Worker, payload: Value, updates: Option<Channel<String>>) -> Result<Value,String> {
    let mut guard = worker.0.lock().map_err(|_| "Worker busy")?;
    if guard.is_none() {
        let dir = std::env::current_exe().map_err(|e|e.to_string())?.parent().unwrap().to_owned();
        let script = dir.join("engine.py");
        if !script.is_file() { return Err("Keep NeuralOS.exe in the folder with engine.py.".into()); }
        let child = Command::new("python.exe").args(["-B","-u","-X","utf8"]).arg(script)
            .current_dir(dir).creation_flags(0x08000000)
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null())
            .spawn().map_err(|e| format!("Python 3.11 is required. {e}"))?;
        *guard = Some(child);
    }
    let child = guard.as_mut().unwrap();
    if writeln!(child.stdin.as_mut().unwrap(), "{}", payload).is_ok() {
        let reader = BufReader::new(child.stdout.as_mut().unwrap());
        for line in reader.lines().map_while(Result::ok) {
            let response: Value = serde_json::from_str(&line).map_err(|e| e.to_string())?;
            if let Some(partial) = response["partial"].as_str() {
                if let Some(channel) = &updates {
                    let _ = channel.send(partial.to_owned());
                }
            } else {
                return Ok(response);
            }
        }
    }
    *guard = None;
    Err("The local engine stopped. Check your Python installation and retry.".into())
}

use tauri::{Manager, menu::{Menu,MenuItem},tray::{TrayIconBuilder,TrayIconEvent,MouseButton,MouseButtonState}};
use tauri_plugin_global_shortcut::{GlobalShortcutExt,ShortcutState};
use std::{thread,time::Duration};

struct Listener(Mutex<Option<Child>>);
struct Registered(bool);

fn show(app: &tauri::AppHandle, event:&str) {
    if let Some(w)=app.get_webview_window("main") {
        let _=w.show();
        let _=w.unminimize();
        let _=w.set_focus();
        if !event.is_empty() { let _=w.eval(format!("window.dispatchEvent(new Event('{}'))",event)); }
    }
}

fn stop(app:&tauri::AppHandle) {
    if let Ok(mut guard)=app.state::<Listener>().0.lock() {
        if let Some(mut child)=guard.take(){let _=child.kill();let _=child.wait();}
    }
}

#[tauri::command]
fn desktop(app:tauri::AppHandle,action:String)->Result<bool,String>{
    match action.as_str() {
        "shortcut"=>return Ok(app.state::<Registered>().0),
        "hide"=>app.get_webview_window("main").unwrap().hide().map_err(|e|e.to_string())?,
        "off"=>stop(&app),
        "on"=>{
            stop(&app);
            let dir=std::env::current_exe().map_err(|e|e.to_string())?.parent().unwrap().to_owned();
            let mut child=Command::new("python.exe").args(["-B","-u","-X","utf8","wake.py"])
                .current_dir(dir).stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::null())
                .creation_flags(0x08000000).spawn().map_err(|e|e.to_string())?;
            let output=child.stdout.take().unwrap();
            let id=child.id();
            *app.state::<Listener>().0.lock().unwrap()=Some(child);
            thread::spawn(move ||{
                for line in BufReader::new(output).lines().map_while(Result::ok) {
                    if app.state::<Listener>().0.lock().unwrap().as_ref().map(Child::id)!=Some(id){return;}
                    if line=="ready"{
                        if let Some(w)=app.get_webview_window("main"){
                            let _=w.eval("window.dispatchEvent(new Event('wake-ready'))");
                        }
                    } else if line=="wake" {show(&app,"voice-wake");}
                }
                let listener=app.state::<Listener>();
                let mut lock=listener.0.lock().unwrap();
                if lock.as_ref().map(Child::id)==Some(id){
                    if let Some(mut process)=lock.take(){let _=process.wait();}
                    drop(lock);
                    show(&app,"wake-failed");
                }
            });
        }
        _=>return Err("Unknown desktop action".into())
    }
    Ok(true)
}

#[tauri::command]
async fn request(app: tauri::AppHandle, payload: Value) -> Result<Value,String> {
    dispatch(app, payload, None).await
}

#[tauri::command]
async fn stream_request(app: tauri::AppHandle, payload: Value, updates: Channel<String>) -> Result<Value,String> {
    dispatch(app, payload, Some(updates)).await
}

async fn dispatch(app: tauri::AppHandle, payload: Value, updates: Option<Channel<String>>) -> Result<Value,String> {
    if payload["action"] == "stop_reply" || updates.is_some() {
        let signal = std::env::temp_dir().join(format!("neuralos-{}.cancel", std::process::id()));
        if payload["action"] == "stop_reply" {
            std::fs::write(signal, b"stop").map_err(|e| e.to_string())?;
            return Ok(Value::Null);
        }
        if signal.exists() {
            std::fs::remove_file(signal).map_err(|e| e.to_string())?;
        }
    }
    if payload["action"] == "voice_level" {
        let path = std::env::temp_dir().join(format!("neuralos-{}.level", std::process::id()));
        let level = std::fs::read_to_string(path).ok().and_then(|s| s.parse::<u8>().ok());
        return Ok(serde_json::json!(level));
    }
    // The worker lock is held for the entire dictation request.
    if payload["action"] == "stop_voice" || payload["action"] == "voice" {
        let signal = std::env::temp_dir().join(format!("neuralos-{}.stop", std::process::id()));
        if payload["action"] == "stop_voice" {
            std::fs::write(signal, b"stop").map_err(|e| e.to_string())?;
            return Ok(Value::Null);
        }
        if signal.exists() {
            std::fs::remove_file(signal).map_err(|e| e.to_string())?;
        }
    }
    let capture=payload["action"]=="capture";
    if capture {app.get_webview_window("main").unwrap().hide().map_err(|e|e.to_string())?;}
    let worker=app.clone();
    let result=tauri::async_runtime::spawn_blocking(move ||{
        if capture {thread::sleep(Duration::from_millis(420));}
        exchange(&worker.state::<Worker>(),payload,updates)
    }).await;
    if capture {show(&app,"");}
    result.map_err(|e|e.to_string())?
}

fn main(){
    tauri::Builder::default()
        .manage(Worker(Mutex::new(None)))
        .manage(Listener(Mutex::new(None)))
        .plugin(tauri_plugin_global_shortcut::Builder::new().build())
        .setup(|app|{
            let registered=app.global_shortcut().on_shortcut("Ctrl+Alt+M",|app,_,event|{
                if event.state==ShortcutState::Pressed {show(app,"summon");}
            }).is_ok();
            app.manage(Registered(registered));
            let open=MenuItem::with_id(app,"show","Show NeuralOS",true,None::<&str>)?;
            let quit=MenuItem::with_id(app,"quit","Quit NeuralOS",true,None::<&str>)?;
            let menu=Menu::with_items(app,&[&open,&quit])?;
            TrayIconBuilder::new().icon(app.default_window_icon().unwrap().clone())
                .tooltip("NeuralOS").menu(&menu).show_menu_on_left_click(false)
                .on_menu_event(|app,event|match event.id.as_ref(){
                    "show"=>show(app,""),
                    "quit"=>{stop(app);app.exit(0);},
                    _=>{}
                })
                .on_tray_icon_event(|icon,event|{
                    if let TrayIconEvent::Click {button:MouseButton::Left,button_state:MouseButtonState::Up,..}=event{
                        show(icon.app_handle(),"");
                    }
                }).build(app)?;
            Ok(())
        })
        .on_window_event(|w,event|{
            if let tauri::WindowEvent::Destroyed=event {stop(w.app_handle());}
        })
        .invoke_handler(tauri::generate_handler![request,stream_request,desktop])
        .run(tauri::generate_context!()).expect("Cannot start NeuralOS");
}
