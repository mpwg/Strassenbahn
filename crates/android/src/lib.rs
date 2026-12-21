// SPDX-License-Identifier: AGPL-3.0-or-later
#![cfg(target_os = "android")]
#![deny(unsafe_code)]

// SAFETY: Einziger Export dieses Namens. android-activity ruft den Einstieg
// mit der Rust-ABI und dem von winit verwendeten AndroidApp-Typ auf.
#[allow(unsafe_code)]
#[unsafe(no_mangle)]
fn android_main(app: strassenbahn::AndroidApp) {
    if let Err(error) = strassenbahn::run_android(app) {
        eprintln!("Straßenbahn konnte nicht starten: {error:#}");
    }
}
