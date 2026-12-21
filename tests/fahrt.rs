// SPDX-License-Identifier: AGPL-3.0-or-later
use strassenbahn::{
    game::{Decision, Direction, Game, Input},
    route::Route,
};
fn fahren(g: &mut Game, r: &Route, mut input: Input, n: usize) {
    for _ in 0..n {
        g.step(r, input, 0.02);
        input.door = false;
        input.turn = None;
    }
}
#[test]
fn ring_von_oper_bis_urania_mit_sechs_weichen() {
    let r = Route::load().unwrap();
    assert_eq!(r.names[0], "Oper, Karlsplatz");
    assert_eq!(r.names[9], "Julius-Raab-Platz");
    assert!((3730.0..3770.0).contains(&(r.at[9] - r.at[0])));
    assert_eq!(r.switches.len(), 6);
    for (i, s) in r.at.iter().enumerate() {
        assert!(r.frame(*s).0.distance(r.stops[i]) < 0.7);
    }
}
#[test]
fn weiche_nur_einmal_und_nicht_zu_frueh() {
    let r = Route::load().unwrap();
    let mut g = Game::new(&r);
    let cmd = Input {
        turn: Some(Direction::Right),
        ..Input::default()
    };
    g.step(&r, cmd, 0.02);
    assert_eq!(g.score, 0);
    g.s = r.switches[0] - 40.;
    g.next = 2;
    g.step(&r, cmd, 0.02);
    assert_eq!((g.score, g.combo), (150, 1));
    g.step(&r, cmd, 0.02);
    assert_eq!((g.score, g.combo), (150, 1));
    assert_eq!(g.decisions[0], Decision::Player);
}
#[test]
fn automatik_verliert_weder_punkte_noch_serie() {
    let r = Route::load().unwrap();
    let mut g = Game::new(&r);
    g.s = r.switches[0] - 3.2;
    g.speed = 12.;
    g.next = 2;
    g.combo = 3;
    g.score = 550;
    fahren(
        &mut g,
        &r,
        Input {
            turn: Some(Direction::Left),
            ..Input::default()
        },
        20,
    );
    assert_eq!(g.decisions[0], Decision::Auto);
    assert_eq!((g.score, g.combo), (550, 3));
}
#[test]
fn auch_ohne_weichentasten_alle_zehn_stationen_mit_bremshilfe() {
    let r = Route::load().unwrap();
    let mut g = Game::new(&r);
    let mut calls = Vec::new();
    for _ in 0..60000 {
        let ev = g.step(
            &r,
            Input {
                throttle: 1.,
                assist: true,
                ..Input::default()
            },
            0.02,
        );
        if let Some(i) = ev.next {
            calls.push(i)
        }
        if g.finished {
            break;
        }
    }
    assert!(g.finished, "{} m, Ziel {}, v={}", g.s, g.next, g.speed);
    assert_eq!(g.served, 10);
    assert_eq!(g.combo, 9);
    assert_eq!(calls, (1..10).collect::<Vec<_>>());
    assert!(g.decisions.iter().all(|d| *d == Decision::Auto));
}
#[test]
fn tueren_lassen_sich_selbst_bedienen_und_sichern_den_stand() {
    let r = Route::load().unwrap();
    let mut g = Game::new(&r);
    let input = Input {
        manual: true,
        throttle: 1.,
        ..Input::default()
    };
    fahren(&mut g, &r, input, 200);
    assert_eq!(g.s, r.at[0]);
    assert_eq!(g.door(), 0.);
    fahren(
        &mut g,
        &r,
        Input {
            door: true,
            ..input
        },
        250,
    );
    assert_eq!(g.door(), 1.);
    assert_eq!(g.next, 0);
    fahren(
        &mut g,
        &r,
        Input {
            door: true,
            ..input
        },
        120,
    );
    assert_eq!(g.door(), 0.);
    assert_eq!(g.next, 1);
    assert!(g.s > r.at[0]);
}

#[test]
fn mit_sechs_weichen_zum_selben_ziel() {
    let r = Route::load().unwrap();
    let mut g = Game::new(&r);
    for _ in 0..16000 {
        let turn = g.upcoming(&r).map(|(_, dir, _)| dir);
        g.step(
            &r,
            Input {
                turn,
                throttle: 1.,
                assist: true,
                ..Default::default()
            },
            0.03,
        );
        if g.finished {
            break;
        }
    }
    assert!(g.finished && g.served == 10);
    assert_eq!(g.combo, 15);
    assert!(g.decisions.iter().all(|d| *d == Decision::Player));
    assert_eq!(g.score, 9 * 200 + 6 * 150 + 25 * (14 * 15 / 2));
}

#[test]
fn zuruecksetzen_oder_zwischenhalt_verpassen() {
    let r = Route::load().unwrap();
    let mut g = Game::new(&r);
    g.s = r.at[1] + 24.;
    g.next = 1;
    g.combo = 3;
    fahren(
        &mut g,
        &r,
        Input {
            brake: 1.,
            ..Default::default()
        },
        620,
    );
    assert_eq!((g.next, g.combo), (2, 4));
    g.s = r.at[2] + 30.1;
    fahren(&mut g, &r, Input::default(), 1);
    assert_eq!((g.next, g.combo), (3, 0));
}
