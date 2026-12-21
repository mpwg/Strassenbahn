// SPDX-License-Identifier: AGPL-3.0-or-later
use crate::{
    assets,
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
mod hud;
pub use hud::Button;
use hud::Hud;

pub struct Play {
    pub route: Route,
    pub game: Game,
    pub keys: Controls,
    street: world::StreetLife,
    pub kind: usize,
    pub selected: usize,
    pub started: bool,
    first_announcement: bool,
    pub cockpit: bool,
    pub assist: bool,
    pub manual: bool,
    pub muted: bool,
    pub touch_ui: bool,
    pub quality: Option<Quality>,
    pub quit: bool,
}

impl Play {
    pub fn new() -> Result<Self> {
        assets::validate()?;
        mesh::validate()?;
        tram::validate()?;
        wien::validate()?;
        let route = Route::load()?;
        world::tracks(&mut mesh::Mesh::default(), &route)?;
        Ok(Self {
            street: world::StreetLife::load()?,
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
            quality: cfg!(target_os = "android").then_some(Quality::Tablet),
            quit: false,
        })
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
        let ev = self.game.step(&self.route, i, dt);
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
            let eye = tram::eye(r, kind, s);
            let dir = Vec2::from_angle(look.x).rotate(tram::forward(r, kind, s));
            return View {
                eye,
                target: eye + xyz(dir, (-0.19 - look.y).tan()),
                fov: 64f32.to_radians(),
            };
        }
        // Die Sehne über mehrere Wagenteile hält die Verfolgerkamera in Gleisbögen ruhig.
        let tail = r.frame(s - len).0;
        let ahead = (p - tail).normalize_or(f);
        let aim = tail.lerp(p, 0.52);
        let delta = Vec2::from_angle(look.x).rotate(aim - tail + ahead * 10. - ahead.perp() * 2.85);
        View {
            eye: xyz(aim - delta, (8.35 + look.y * 7.).max(2.)),
            target: xyz(aim + ahead * 5., 2.05),
            fov: 50f32.to_radians(),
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
        let mut cmd = gfx.draw(out, view, &m, (!menu).then(|| (g.zone(r), g.inside(r))));
        gfx.frame_mesh = m;
        hud.draw(&gfx.device, &gfx.queue, &mut cmd, out, gfx.size, self);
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
    p.key(Enter);
    p.tick(0.1);
    save(&p, "Oper")?;
    for kind in 0..4 {
        p.kind = kind;
        p.game.next = kind + 1;
        p.game.s = p.route.at[p.game.next] - 84.;
        for (v, s) in p.game.decisions.iter_mut().zip(&p.route.switches) {
            *v = if *s <= p.game.s + 3. {
                crate::game::Decision::Auto
            } else {
                crate::game::Decision::Pending
            };
        }
        p.game.exchange = None;
        p.game.speed = 9.;
        p.cockpit = false;
        save(&p, &format!("Fahrt-{kind}"))?;
        p.cockpit = true;
        save(&p, &format!("Kabine-{kind}"))?;
    }
    p.game.decisions.fill(crate::game::Decision::Pending);
    p.game.s = p.route.switches[0] - 37.;
    p.game.next = p.route.at.partition_point(|s| *s < p.game.s);
    p.touch_ui = true;
    save(&p, "Weiche")?;
    p.keys.look.x = 0.95;
    save(&p, "Seitenblick")?;
    p.pause();
    save(&p, "Pause")?;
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
