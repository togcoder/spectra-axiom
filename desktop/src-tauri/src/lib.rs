use serde::Serialize;
use std::env;
use std::io::{BufRead, BufReader};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::{Arc, Mutex};
use tauri::{Manager, RunEvent, State};
use tauri_plugin_dialog::DialogExt;

#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

#[derive(Default)]
struct BackendInner {
    child: Option<Child>,
    url: Option<String>,
    port: Option<u16>,
    error: Option<String>,
}

#[derive(Clone, Default)]
struct BackendState(Arc<Mutex<BackendInner>>);

#[derive(Serialize)]
struct BootStatus {
    ready: bool,
    url: Option<String>,
    port: Option<u16>,
    error: Option<String>,
}

#[derive(Serialize)]
struct PlatformInfo {
    os: String,
    arch: String,
    backend_url: Option<String>,
    backend_port: Option<u16>,
}

#[tauri::command]
fn get_boot_status(state: State<'_, BackendState>) -> BootStatus {
    let guard = state.0.lock().unwrap_or_else(|e| e.into_inner());
    BootStatus {
        ready: guard.url.is_some(),
        url: guard.url.clone(),
        port: guard.port,
        error: guard.error.clone(),
    }
}

#[tauri::command]
fn get_platform_info(state: State<'_, BackendState>) -> PlatformInfo {
    let guard = state.0.lock().unwrap_or_else(|e| e.into_inner());
    PlatformInfo {
        os: env::consts::OS.to_string(),
        arch: env::consts::ARCH.to_string(),
        backend_url: guard.url.clone(),
        backend_port: guard.port,
    }
}

#[tauri::command]
async fn pick_folder(app: tauri::AppHandle) -> Result<Option<String>, String> {
    let (tx, rx) = std::sync::mpsc::channel();
    app.dialog().file().pick_folder(move |folder| {
        let out = folder.and_then(|f| f.into_path().ok()).map(|p| p.to_string_lossy().to_string());
        let _ = tx.send(out);
    });
    rx.recv().map_err(|e| format!("Dialog interrupted: {e}"))
}

fn find_repo_root() -> Option<PathBuf> {
    if let Ok(exe) = env::current_exe() {
        for anc in exe.ancestors() {
            if anc.join("src").join("spectra_axiom").is_dir() {
                return Some(anc.to_path_buf());
            }
        }
    }
    if let Ok(cwd) = env::current_dir() {
        for anc in cwd.ancestors() {
            if anc.join("src").join("spectra_axiom").is_dir() {
                return Some(anc.to_path_buf());
            }
        }
    }
    None
}

fn build_backend_command(app: &tauri::AppHandle) -> Result<Command, String> {
    // 1. Explicit env override
    if let Ok(bin) = env::var("SPECTRA_AXIOM_BACKEND_BIN") {
        let p = PathBuf::from(bin.trim());
        if p.is_file() {
            let mut cmd = Command::new(p);
            cmd.args(["--serve-api", "--port", "0"]);
            return Ok(cmd);
        }
    }

    // 2. Bundled sidecar next to Tauri binary or in resource dir
    let sidecar_names: &[&str] = if cfg!(target_os = "windows") {
        &[
            "spectra-axiom-backend.exe",
            "spectra-axiom-win11-enterprise.exe",
            "spectra-axiom-win11-portable.exe",
        ]
    } else {
        &["spectra-axiom-backend", "spectra-axiom-linux", "spectra-axiom"]
    };

    let mut search_dirs: Vec<PathBuf> = Vec::new();
    if let Ok(exe) = env::current_exe() {
        if let Some(dir) = exe.parent() {
            search_dirs.push(dir.to_path_buf());
            search_dirs.push(dir.join("backend"));
        }
    }
    if let Ok(res_dir) = app.path().resource_dir() {
        search_dirs.push(res_dir.clone());
        search_dirs.push(res_dir.join("backend"));
    }

    for dir in &search_dirs {
        for name in sidecar_names {
            let cand = dir.join(name);
            if cand.is_file() {
                let mut cmd = Command::new(cand);
                cmd.args(["--serve-api", "--port", "0"]);
                return Ok(cmd);
            }
        }
    }

    // 3. Python environment (local repo .venv or system python3/python)
    let repo_root = find_repo_root();
    let mut py_candidates: Vec<PathBuf> = Vec::new();
    if let Some(ref root) = repo_root {
        if cfg!(target_os = "windows") {
            py_candidates.push(root.join(".venv").join("Scripts").join("python.exe"));
        } else {
            py_candidates.push(root.join(".venv").join("bin").join("python3"));
            py_candidates.push(root.join(".venv").join("bin").join("python"));
        }
    }

    let chosen_py: PathBuf = py_candidates
        .into_iter()
        .find(|p| p.is_file())
        .unwrap_or_else(|| {
            if cfg!(target_os = "windows") {
                PathBuf::from("python")
            } else {
                PathBuf::from("python3")
            }
        });

    let mut cmd = Command::new(chosen_py);
    cmd.args(["-u", "-m", "spectra_axiom.cli", "--serve-api", "--port", "0"]);
    if let Some(ref root) = repo_root {
        let src_dir = root.join("src");
        if src_dir.is_dir() {
            let existing = env::var("PYTHONPATH").unwrap_or_default();
            let sep = if cfg!(target_os = "windows") { ";" } else { ":" };
            let combined = if existing.is_empty() {
                src_dir.to_string_lossy().to_string()
            } else {
                format!("{}{}{}", src_dir.to_string_lossy(), sep, existing)
            };
            cmd.env("PYTHONPATH", combined);
        }
        cmd.current_dir(root);
    }
    Ok(cmd)
}

fn spawn_backend(app: &tauri::AppHandle, state: BackendState) {
    let mut cmd = match build_backend_command(app) {
        Ok(c) => c,
        Err(err) => {
            if let Ok(mut g) = state.0.lock() {
                g.error = Some(err);
            }
            return;
        }
    };

    cmd.stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .env("PYTHONUNBUFFERED", "1")
        .env("SPECTRA_AXIOM_NO_BROWSER", "1");

    #[cfg(target_os = "windows")]
    {
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        cmd.creation_flags(CREATE_NO_WINDOW);
    }

    let mut child = match cmd.spawn() {
        Ok(c) => c,
        Err(err) => {
            if let Ok(mut g) = state.0.lock() {
                g.error = Some(format!(
                    "Failed to launch Spectra-Axiom backend: {err}\n\
                     Ensure Python 3.10+ with spectra-axiom installed is on PATH, \
                     or place spectra-axiom-backend next to this executable."
                ));
            }
            return;
        }
    };

    let stdout = child.stdout.take();
    let stderr = child.stderr.take();
    if let Ok(mut g) = state.0.lock() {
        g.child = Some(child);
    }

    let app_handle = app.clone();
    let state_reader = state.clone();
    std::thread::spawn(move || {
        if let Some(out) = stdout {
            let reader = BufReader::new(out);
            let mut ready_sent = false;
            for line in reader.lines().map_while(Result::ok) {
                if !ready_sent {
                    if let Some(rest) = line.strip_prefix("SPECTRA_AXIOM_READY ") {
                        if let Ok(val) = serde_json::from_str::<serde_json::Value>(rest.trim()) {
                            let url = val.get("url").and_then(|u| u.as_str()).map(|s| s.to_string());
                            let port = val.get("port").and_then(|p| p.as_u64()).map(|p| p as u16);
                            if let Some(ref ready_url) = url {
                                if let Ok(mut g) = state_reader.0.lock() {
                                    g.url = url.clone();
                                    g.port = port;
                                    g.error = None;
                                }
                                if let Some(win) = app_handle.get_webview_window("main") {
                                    if let Ok(parsed) = ready_url.parse() {
                                        let _ = win.navigate(parsed);
                                    }
                                }
                                ready_sent = true;
                            }
                        }
                    }
                }
            }
        }
    });

    // Capture stderr in case backend exits early before ready
    let state_err = state.clone();
    std::thread::spawn(move || {
        if let Some(err_stream) = stderr {
            let reader = BufReader::new(err_stream);
            let mut lines: Vec<String> = Vec::new();
            for line in reader.lines().map_while(Result::ok) {
                lines.push(line);
                if lines.len() > 25 {
                    lines.remove(0);
                }
            }
            if !lines.is_empty() {
                if let Ok(mut g) = state_err.0.lock() {
                    if g.url.is_none() && g.error.is_none() {
                        g.error = Some(lines.join("\n"));
                    }
                }
            }
        }
    });
}

fn shutdown_backend(state: &BackendState) {
    if let Ok(mut g) = state.0.lock() {
        if let Some(mut child) = g.child.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

pub fn run() {
    let backend_state = BackendState::default();
    let state_for_setup = backend_state.clone();
    let state_for_exit = backend_state.clone();

    let app = tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(backend_state)
        .invoke_handler(tauri::generate_handler![
            get_boot_status,
            get_platform_info,
            pick_folder
        ])
        .setup(move |app| {
            spawn_backend(app.handle(), state_for_setup.clone());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building Spectra-Axiom desktop application");

    app.run(move |_app_handle, event| {
        if matches!(event, RunEvent::Exit) {
            shutdown_backend(&state_for_exit);
        }
    });
}
