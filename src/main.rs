// SPDX-License-Identifier: AGPL-3.0-or-later
#[cfg(not(target_os = "android"))]
fn main() -> anyhow::Result<()> {
    strassenbahn::app::run()
}
#[cfg(target_os = "android")]
fn main() {}
