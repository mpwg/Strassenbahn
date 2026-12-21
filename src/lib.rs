// SPDX-License-Identifier: AGPL-3.0-or-later
pub mod assets;
pub mod game;
pub mod mesh;
pub mod model;
pub mod route;
pub mod controls;
pub mod tram;
pub mod wien;
pub mod world;
mod rig;
pub mod render;
pub mod ton;
pub mod app;
#[cfg(target_os = "android")]
pub use app::run_android;
#[cfg(target_os = "android")]
pub use winit::platform::android::activity::AndroidApp;
