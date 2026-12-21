// SPDX-License-Identifier: AGPL-3.0-or-later
pub mod app;
pub mod assets;
pub mod controls;
pub mod game;
pub mod mesh;
pub mod model;
pub mod render;
mod rig;
pub mod route;
pub mod ton;
pub mod tram;
pub mod wien;
pub mod world;
#[cfg(target_os = "android")]
pub use app::run_android;
#[cfg(target_os = "android")]
pub use winit::platform::android::activity::AndroidApp;
