//! JARVIS desktop shell.
//!
//! Hosts the HUD in a frameless, transparent, always-on-top window with:
//! - a system tray (Show/Hide, Quit; left-click toggles too)
//! - a global hotkey (Ctrl+Shift+J) that toggles the HUD from anywhere

use tauri::{
    menu::{Menu, MenuItem},
    tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent},
    Manager,
};
use tauri_plugin_global_shortcut::{Shortcut, ShortcutState};

const TOGGLE_SHORTCUT: &str = "ctrl+shift+j";

/// Show the HUD if hidden, hide it if visible.
fn toggle_window(window: &tauri::WebviewWindow) {
    if window.is_visible().unwrap_or(false) {
        let _ = window.hide();
    } else {
        let _ = window.show();
        let _ = window.set_focus();
    }
}

fn toggle_main(app: &tauri::AppHandle) {
    if let Some(window) = app.get_webview_window("main") {
        toggle_window(&window);
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_shortcuts([TOGGLE_SHORTCUT])
                .expect("invalid shortcut definition")
                .with_handler(|app, shortcut, event| {
                    let expected: Shortcut = TOGGLE_SHORTCUT.parse().unwrap();
                    if event.state() == ShortcutState::Pressed && shortcut == &expected {
                        toggle_main(app);
                    }
                })
                .build(),
        )
        .setup(|app| {
            let show = MenuItem::with_id(app, "toggle", "Show / Hide", true, None::<&str>)?;
            let quit = MenuItem::with_id(app, "quit", "Quit JARVIS", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&show, &quit])?;

            TrayIconBuilder::with_id("jarvis-tray")
                .icon(app.default_window_icon().expect("missing app icon").clone())
                .tooltip("JARVIS — Ctrl+Shift+J to toggle")
                .menu(&menu)
                .show_menu_on_left_click(false)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "toggle" => toggle_main(app),
                    "quit" => app.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        toggle_main(tray.app_handle());
                    }
                })
                .build(app)?;

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running JARVIS shell");
}
