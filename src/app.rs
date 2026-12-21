// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::{
    controls::Controls,
    game::Game,
    mesh::{self, xyz},
    render::{Quality, Renderer, View},
    route::Route,
    ton, tram, wien, world,
};
use anyhow::Result;
use glam::Vec2;
use winit::{
    event::TouchPhase,
    keyboard::KeyCode::{self, *},
};
mod federung;
mod hud;
pub use hud::Button;
use hud::Hud;

pub struct Play {
    pub route: Route,
    pub game: Game,
    pub keys: Controls,
    street: world::StreetLife,
    federung: federung::Federung,
    pub kind: usize,
    pub selected: usize,
    pub started: bool,
    first_announcement: bool,
    pub cockpit: bool,
    pub assist: bool,
    pub manual: bool,
    pub muted: bool,
    pub touch_ui: bool,
    hide_hud: bool,
    pub quality: Option<Quality>,
    pub quit: bool,
}

impl Play {
    pub fn new() -> Result<Self> {
        let route = Route::load()?;
        mesh::validate()?;
        tram::validate()?;
        wien::validate()?;
        world::tracks(&mut mesh::Mesh::default(), &route)?;
        Ok(Self {
            street: world::StreetLife::load()?,
            federung: federung::Federung::load()?,
            game: Game::new(&route),
            route,
            keys: Controls {
                paused: true,
                ..Default::default()
            },
            selected: 3,
            kind: 3,
            started: false,
            first_announcement: false,
            cockpit: false,
            assist: false,
            manual: false,
            muted: false,
            touch_ui: cfg!(target_os = "android"),
            hide_hud: false,
            quality: cfg!(target_os = "android").then_some(Quality::Tablet),
            quit: false,
        })
    }
    fn freie_sicht(&self) -> bool {
        self.hide_hud && !self.touch_ui && !self.keys.paused
    }
    fn running(&self) -> bool {
        self.started && !self.game.finished
    }
    pub fn pause(&mut self) {
        self.keys.clear();
        self.keys.paused = true;
        self.selected = self.kind;
    }
    fn start(&mut self, fresh: bool) {
        if fresh || !self.running() {
            self.game = Game::new(&self.route);
            self.federung.reset();
            self.kind = self.selected;
            self.started = true;
            self.first_announcement = true;
        }
        self.keys.clear();
        self.keys.paused = false;
    }
    pub fn key(&mut self, k: KeyCode) {
        let menu = self.keys.paused;
        match k {
            Escape if menu && !self.running() => self.quit = true,
            Escape | KeyP if menu => self.start(false),
            Escape | KeyP => self.pause(),
            Digit1 | Digit2 | Digit3 | Digit4 if menu => {
                self.selected = [Digit1, Digit2, Digit3, Digit4]
                    .iter()
                    .position(|v| *v == k)
                    .unwrap()
            }
            ArrowLeft if menu => self.selected = (self.selected + 3) % 4,
            ArrowRight | Tab if menu => self.selected = (self.selected + 1) % 4,
            Enter | Space if menu => self.start(self.selected != self.kind),
            KeyR => self.start(true),
            KeyC => {
                self.cockpit = !self.cockpit;
                self.keys.look = Vec2::ZERO;
            }
            KeyB => self.assist = !self.assist,
            KeyT => self.manual = !self.manual,
            KeyM => self.muted = !self.muted,
            F2 if !menu && !self.touch_ui => self.hide_hud = !self.hide_hud,
            F3 => {
                let q = match self.quality.unwrap_or(Quality::Hoch) {
                    Quality::Tablet => Quality::Mittel,
                    Quality::Mittel => Quality::Hoch,
                    Quality::Hoch => Quality::Ultra,
                    Quality::Ultra => Quality::Tablet,
                };
                self.quality = Some(q);
                self.game.notify(format!("Grafik · {q:?}"));
            }
            _ if !menu => self.keys.command(k),
            _ => {}
        }
    }
    pub fn touch(&mut self, size: [u32; 2], id: u64, point: Vec2, phase: TouchPhase) {
        let mut key = None;
        if phase == TouchPhase::Started {
            key = self
                .buttons(size)
                .iter()
                .find(|b| b.rect.contains(egui::pos2(point.x, point.y)))
                .map(|b| b.key);
            if let Some(k) = key
                && (self.keys.paused
                    || !matches!(
                        k,
                        KeyW | KeyS | KeyH | Space | ArrowLeft | ArrowUp | ArrowRight
                    ))
            {
                self.key(k);
                return;
            }
        }
        if !self.keys.paused {
            self.keys.touch(id, key, point, phase);
        }
    }
    pub fn tick(&mut self, dt: f32) -> ton::Frame {
        if self.keys.paused {
            return ton::Frame {
                kind: self.kind,
                paused: true,
                ..Default::default()
            };
        }
        if !self.keys.pad {
            self.keys.recentre(dt);
        }
        let mut i = self.keys.input();
        i.manual = self.manual;
        i.assist = self.assist;
        let prev = self.game.speed;
        let ev = self.game.step(&self.route, i, dt);
        self.federung
            .step(self.kind, &self.route, &self.game, prev, dt);
        if self.game.finished {
            self.pause();
        }
        let g = &self.game;
        let f = |s| self.route.frame(s).1;
        ton::Frame {
            kind: self.kind,
            speed: g.speed,
            throttle: i.throttle,
            brake: i.brake,
            door: g.door(),
            curve: (f(g.s - 4.).angle_to(f(g.s + 4.)).abs() * 3.).min(1.),
            bell: self.keys.horn || self.keys.pressed(KeyH),
            switch: ev.switch,
            oncoming: self.street.oncoming(&self.route, g),
            next: if std::mem::take(&mut self.first_announcement) {
                Some(0)
            } else {
                ev.next
            },
            paused: self.keys.paused,
            muted: self.muted,
        }
    }

    fn view(&self, s: f32, kind: usize) -> View {
        let r = &self.route;
        let (p, f) = r.frame(s);
        let len = tram::length(kind);
        if self.keys.paused {
            let from = p + 11. * f + 10. * f.perp();
            let at = p - 0.27 * len * f;
            let right = (at - from).normalize().perp();
            return View {
                eye: xyz(from, 3.2),
                target: xyz(at - 5.0 * right, 1.8),
                fov: 43f32.to_radians(),
            };
        }
        let look = self.keys.look;
        if self.cockpit {
            let cab = tram::forward(r, kind, s);
            let motion = self.federung.position;
            let eye = tram::eye(r, kind, s) + xyz(cab.perp() * motion.x + cab * motion.z, motion.y);
            let dir = Vec2::from_angle(look.x).rotate(cab);
            let nod = 0.18 * motion.z * look.x.cos();
            return View {
                eye,
                target: eye + xyz(dir, (-0.19 - look.y - nod).tan()),
                fov: 64f32.to_radians(),
            };
        }
        // Die Sehne über mehrere Wagenteile hält die Verfolgerkamera in Gleisbögen ruhig.
        let tail = r.frame(s - len).0;
        let ahead = (p - tail).normalize_or(f);
        let aim = tail.lerp(p, 0.52);
        let delta = Vec2::from_angle(look.x).rotate(aim - tail + ahead * 10. - ahead.perp() * 2.85);
        let side = look.x.sin().abs();
        let target = aim + ahead * 5. * (1. - side);
        let desired = aim - delta * (1. + 0.12 * side);
        let reach = r
            .clear_view(target, desired)
            .min(wien::camera_limit(target, desired));
        let eye = target.lerp(desired, reach);
        View {
            eye: xyz(eye, (8.35 + look.y * 7. + (1. - reach) * 7.).max(2.)),
            target: xyz(target, 2.05 + side * reach * 2.35),
            fov: (50. + side * 5.).to_radians(),
        }
    }
    fn draw(
        &self,
        gfx: &mut Renderer,
        hud: &mut Hud,
        out: &wgpu::TextureView,
    ) -> wgpu::CommandEncoder {
        let menu = self.keys.paused;
        let g = &self.game;
        let r = &self.route;
        let (s, kind) = if menu {
            (r.at[0] + 74., self.selected)
        } else {
            (g.s, self.kind)
        };
        let view = self.view(s, kind);
        let mut m = std::mem::take(&mut gfx.frame_mesh);
        m.vertices.clear();
        m.lod_pairs.clear();
        #[cfg(target_os = "android")]
        {
            m.view = gfx.actor_view(&view);
        }
        m.detail_eye = (gfx.quality == Quality::Ultra).then_some(view.eye);
        if !menu {
            self.street.draw(&mut m, r, g, kind, view.eye);
            gfx.particles(&mut m, view.eye, r.frame(s).0, g.speed, g.clock);
        }
        tram::draw(
            &mut m,
            r,
            kind,
            s,
            if menu { 0. } else { g.door() },
            !menu && self.cockpit,
            if menu { 0. } else { g.speed },
        );
        gfx.scene_time = g.clock;
        let mut cmd = gfx.draw(
            out,
            view,
            &m,
            (!menu && !self.freie_sicht()).then(|| (g.zone(r), g.inside(r))),
        );
        gfx.frame_mesh = m;
        if !self.freie_sicht() {
            hud.draw(&gfx.device, &gfx.queue, &mut cmd, out, gfx.size, self);
        }
        cmd
    }
}

#[cfg(not(target_os = "android"))]
pub fn pictures(folder: &str) -> Result<()> {
    std::fs::create_dir_all(folder)?;
    let mut p = Play::new()?;
    let gpu = crate::render::Gpu::new(false);
    let mut gfx = Renderer::for_route(&gpu, None, [1440, 810], &p.route, Some(Quality::Hoch))?;
    let mut hud = Hud::new(&gfx.device, gfx.format);
    let canvas = gfx.canvas();
    let out = canvas.create_view(&Default::default());
    let mut save = |p: &Play, name: &str| -> Result<()> {
        let cmd = p.draw(&mut gfx, &mut hud, &out);
        gfx.save(cmd, &canvas, &format!("{folder}/{name}.png"))
    };
    save(&p, "Auswahl")?;
    p.assist = true;
    for kind in 0..4 {
        p.selected = kind;
        p.key(Enter);
        p.keys.held.insert(KeyW);
        p.cockpit = false;
        p.touch_ui = false;
        let photo = p.route.at[kind + 1] - 84.;
        if kind == 3 {
            p.tick(0.08);
            save(&p, "Oper")?;
        }
        // Zeit vorspulen, die Fahrregeln und der Punktestand bleiben dieselben.
        while !p.game.finished {
            anyhow::ensure!(
                p.game.clock < 540.,
                "Vergleichsfahrt stockt bei Halt {}",
                p.game.next + 1
            );
            let old = p.game.s;
            if let Some((_, dir, left)) = p.game.upcoming(&p.route)
                && left < 34.
            {
                p.keys.turn_key = Some(dir);
            }
            p.tick(0.05);
            let new_s = p.game.s;
            let at = |s: f32| old < s && s <= new_s;
            if at(photo) {
                p.cockpit = false;
                save(&p, &format!("Fahrt-{kind}"))?;
                p.cockpit = true;
                save(&p, &format!("Kabine-{kind}"))?;
            }
            if kind != 3 {
                continue;
            }
            if at(87.) || at(104.) {
                p.hide_hud = true;
                p.cockpit = at(87.);
                save(&p, if p.cockpit { "Gegenkurs" } else { "Begegnung" })?;
                p.hide_hud = false;
            }
            if at(p.route.switches[0] - 37.) {
                p.touch_ui = true;
                p.cockpit = true;
                save(&p, "Weiche")?;
                p.keys.look.x = 0.95;
                save(&p, "Seitenblick")?;
                p.keys.look = Vec2::ZERO;
                p.pause();
                save(&p, "Pause")?;
                p.key(KeyP);
                p.keys.held.insert(KeyW);
                p.touch_ui = false;
            }
            for (s, yaw, pitch, name) in [
                (175., 1.45, -0.26, "Staatsoper"),
                (1070., -0.91, -0.52, "Parlament"),
                (1340., -1.05, -0.55, "Rathaus"),
                (1412., 1.84, -0.25, "Burgtheater"),
                (1793., -0.55, -0.43, "Schottentor"),
                (3429., -0.82, 0.61, "Donaukanal"),
                (3805., -1.05, -0.34, "Urania"),
            ] {
                if at(s) {
                    p.cockpit = false;
                    p.keys.look = Vec2::new(yaw, pitch);
                    save(&p, name)?;
                    p.hide_hud = true;
                    save(&p, &format!("Foto-{name}"))?;
                    p.hide_hud = false;
                    p.keys.look = Vec2::ZERO;
                }
            }
        }
        anyhow::ensure!(
            p.game.served == 10 && p.game.combo == 15,
            "Unvollständige Fahrt"
        );
    }
    save(&p, "Ziel")?;
    Ok(())
}

#[cfg(target_os = "android")]
mod android;
mod screen;
#[cfg(target_os = "android")]
pub use android::run_android;
#[cfg(not(target_os = "android"))]
mod desktop;
#[cfg(not(target_os = "android"))]
pub use desktop::run;
fn audio() -> Option<ton::Ton> {
    ton::Ton::open()
        .inspect_err(|e| eprintln!("Ton nicht verfügbar: {e:#}"))
        .ok()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn freie_sicht_blendet_nie_menue_oder_touchbedienung_aus() {
        let mut p = Play::new().unwrap();
        p.touch_ui = false;
        p.key(Enter);
        p.key(F2);
        assert!(p.freie_sicht());
        p.pause();
        assert!(!p.freie_sicht());
        p.key(KeyP);
        assert!(p.freie_sicht());
        p.touch_ui = true;
        assert!(!p.freie_sicht());
    }

    #[test]
    fn schwenk_vor_der_auskragenden_fassade_des_burgtheaters() {
        let mut p = Play::new().unwrap();
        p.key(Enter);
        p.keys.look = Vec2::new(-1.43, -0.05);
        let v = p.view(1412., p.kind);
        assert!(v.eye.x < -683.6, "Kamera in der Fassade bei {:?}", v.eye);
    }
    #[test]
    fn schwenk_bleibt_vor_den_haeusern_am_kai() {
        let mut p = Play::new().unwrap();
        p.key(Enter);
        let s = 2967.;
        p.keys.look = Vec2::new(-1.45, 0.64);
        let v = p.view(s, p.kind);
        let eye = Vec2::new(v.eye.x, v.eye.z);
        let target = Vec2::new(v.target.x, v.target.z);
        assert!(p.route.clear_view(target, eye) > 0.999);
    }
}
