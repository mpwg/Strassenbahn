// SPDX-License-Identifier: AGPL-3.0-or-later
#[test]
fn materialien_sind_ohne_busspiel_ladbar() {
    use strassenbahn::assets;
    assets::validate().unwrap();
    let layers: Vec<serde_json::Value> = assets::load_json("material/atlas.json").unwrap();
    for layer in layers {
        for key in ["file", "normal", "arm"] {
            if let Some(path) = layer[key].as_str() {
                assert!(!assets::read(path).unwrap().is_empty());
            }
        }
    }
    strassenbahn::mesh::validate().unwrap();
    assert!(assets::read("../Cargo.toml").is_err());
}

#[test]
fn separates_paket_kann_die_fahrdatei_wechseln() {
    assert_eq!(strassenbahn::assets::route_path().unwrap(), "ring.json");
}

#[test]
fn bodenlicht_erfasst_sonnige_und_verschattete_flaechen_in_jedem_quadranten() {
    use strassenbahn::assets;
    let data: serde_json::Value = assets::load_json("material/licht.json").unwrap();
    let map = assets::read(data["bodenschatten"]["datei"].as_str().expect("Lichtfeld")).unwrap();
    let mut image = png::Decoder::new(std::io::Cursor::new(map))
        .read_info()
        .unwrap();
    assert_eq!(image.info().size(), (1024, 1024));
    let mut rgba = vec![0; 4 * 1024 * 1024];
    image.next_frame(&mut rgba).unwrap();
    for q in 0..4 {
        assert!(rgba[q..].iter().step_by(4).any(|&v| v > 245));
        assert!(rgba[q..].iter().step_by(4).any(|&v| v < 90));
    }
}
