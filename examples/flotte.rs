// SPDX-License-Identifier: AGPL-3.0-or-later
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
        tram,
    };
    let path = std::env::args()
        .nth(1)
        .unwrap_or_else(|| "aufnahmen/flotte".into());
    std::fs::create_dir_all(&path)?;
    let r = Route::load()?;
    tram::validate()?;
    strassenbahn::wien::validate()?;
    let gpu = Gpu::new(false);
    let mut gfx = Renderer::for_route(&gpu, None, [1280, 720], &r, Some(Quality::Hoch))?;
    let canvas = gfx.canvas();
    let out = canvas.create_view(&Default::default());
    let s = r.at[0] + 74.;
    let (p, f) = r.frame(s);
    for k in 0..4 {
        for (name, side) in [("vorne", 9.), ("hinten", -9.), ("innen", 0.)] {
            let mut m = Mesh::default();
            tram::draw(&mut m, &r, k, s, 0., side == 0., 10.);
            let view = if side == 0. {
                let eye = tram::eye(&r, k, s);
                View {
                    eye,
                    target: eye + xyz(tram::forward(&r, k, s), -0.192),
                    fov: 64f32.to_radians(),
                }
            } else {
                let eye = xyz(
                    p + f * (if side > 0. { 8. } else { -tram::length(k) - 8. }) + f.perp() * side,
                    3.8,
                );
                View {
                    eye,
                    target: xyz(p - f * tram::length(k) * 0.27, 1.9),
                    fov: 31f32.to_radians(),
                }
            };
            let cmd = gfx.draw(&out, view, &m, None);
            gfx.save(cmd, &canvas, &format!("{path}/{k}-{name}.png"))?;
        }
    }
    Ok(())
}
