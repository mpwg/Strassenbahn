// SPDX-License-Identifier: AGPL-3.0-or-later
//! Gleiche Standorte und Belichtung für den Abgleich mit den Wiener Vorbildern.
#[cfg(target_os = "android")]
fn main() -> anyhow::Result<()> {
    anyhow::bail!("Die Vergleichsbilder werden auf dem Entwicklungsrechner gerendert.")
}

#[cfg(not(target_os = "android"))]
fn main() -> anyhow::Result<()> {
    use strassenbahn::{
        mesh::{Mesh, xyz},
        render::{Gpu, Quality, Renderer, View},
        route::Route,
    };
    let path = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "aufnahmen/strecke".into());
    std::fs::create_dir_all(&path)?;
    let r = Route::load()?;
    strassenbahn::wien::validate()?;
    let gpu = Gpu::new(false);
    let mut gfx = Renderer::for_route(&gpu, None, [1280, 720], &r, Some(Quality::Hoch))?;
    let canvas = gfx.canvas();
    let out = canvas.create_view(&Default::default());
    for (i, s) in r.at.iter().enumerate() {
        let (p, f) = r.frame(s - 32.);
        for (name, dir) in [("vorne", f), ("links", -f.perp()), ("rechts", f.perp())] {
            let eye = xyz(p, 2.4);
            let cmd = gfx.draw(
                &out,
                View {
                    eye,
                    target: eye + xyz(dir, 0.06),
                    fov: 60f32.to_radians(),
                },
                &Mesh::default(),
                None,
            );
            gfx.save(cmd, &canvas, &format!("{path}/{i}-{name}.png"))?;
        }
    }
    Ok(())
}
