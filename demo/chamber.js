/*
 * Chamber geometry for the demo: JS mirror of src/vld/chamber.py (volume, wall area, pump
 * line; dimensions in mm, results in SI) and a three.js model built from the same numbers as
 * cad/build_chamber.py. Defaults come from geometry.js, written from ChamberGeometry.
 */
(function (root) {
  'use strict';
  const MM = 1e-3;

  // Radial branch of inner radius r leaving a cylinder of radius R, `length` beyond the
  // cylinder radius, outside part only (chamber.stub_volume_mm3):
  //   V = pi r^2 (R + length) - integral_{-r}^{r} 2 sqrt(r^2 - y^2) sqrt(R^2 - y^2) dy
  // The integral is done with y = r sin(t) and Simpson's rule (smooth integrand).
  function stubVolumeMm3(R, r, length) {
    const n = 400;
    const h = Math.PI / n;
    let s = 0;
    for (let i = 0; i <= n; i++) {
      const t = -Math.PI / 2 + i * h;
      const y = r * Math.sin(t);
      const f = 2 * (r * Math.cos(t)) * Math.sqrt(R * R - y * y) * r * Math.cos(t);
      s += f * (i === 0 || i === n ? 1 : i % 2 ? 4 : 2);
    }
    return Math.PI * r * r * (R + length) - (s * h) / 3;
  }

  function innerVolume(g) {
    const R = g.inner_diameter / 2;
    const v = Math.PI * R * R * g.inner_height
      + stubVolumeMm3(R, g.pump_port_d / 2, g.pump_port_length)
      + stubVolumeMm3(R, g.gauge_port_d / 2, g.gauge_port_length);
    return v * MM ** 3;
  }

  function wallArea(g) {
    const R = g.inner_diameter / 2;
    let a = 2 * Math.PI * R * g.inner_height + 2 * Math.PI * R * R;
    for (const [d, L] of [[g.pump_port_d, g.pump_port_length], [g.gauge_port_d, g.gauge_port_length]]) {
      a += Math.PI * d * L - Math.PI * (d / 2) ** 2;
    }
    return a * MM ** 2;
  }

  function pumpLine(g) {
    return [g.pump_port_d * MM, (g.pump_port_length + g.gate_valve_length + g.pump_pipe_length) * MM];
  }

  // ---- three.js model (y up). CAD (x, y, z) with z up maps to three (x, z, -y). -------------
  function buildModel(THREE, g) {
    const group = new THREE.Group();
    const steel = new THREE.MeshStandardMaterial({ color: 0xc9ccd1, metalness: 0.75, roughness: 0.32 });
    const flangeMat = new THREE.MeshStandardMaterial({ color: 0xb4b8bf, metalness: 0.8, roughness: 0.28 });
    const valveMat = new THREE.MeshStandardMaterial({ color: 0x2b2e33, metalness: 0.4, roughness: 0.55 });
    const gaugeMat = new THREE.MeshStandardMaterial({ color: 0x1a1a1a, metalness: 0.1, roughness: 0.7 });
    const rubber = new THREE.MeshStandardMaterial({ color: 0x111111, metalness: 0, roughness: 0.95 });
    const lidMat = new THREE.MeshStandardMaterial({ color: 0xc9ccd1, metalness: 0.6, roughness: 0.35,
      transparent: true, opacity: 0.35, depthWrite: false });
    const seg = 96;
    const R = g.inner_diameter / 2;
    const H = g.inner_height;
    const w = g.wall_thickness;

    // Hollow cylinder (tube) along +y from y0 to y0 + len.
    function tube(rIn, rOut, len, mat) {
      const shape = new THREE.Shape();
      shape.absarc(0, 0, rOut, 0, Math.PI * 2, false);
      const hole = new THREE.Path();
      hole.absarc(0, 0, rIn, 0, Math.PI * 2, true);
      shape.holes.push(hole);
      const geo = new THREE.ExtrudeGeometry(shape, { depth: len, bevelEnabled: false, curveSegments: seg });
      geo.rotateX(-Math.PI / 2); // extrude along +y
      return new THREE.Mesh(geo, mat);
    }
    function add(mesh, name, x, y, z) {
      mesh.position.set(x || 0, y || 0, z || 0);
      mesh.name = name;
      group.add(mesh);
      return mesh;
    }
    // Radial port: tube + end flange, from the vessel outer surface to `len` beyond R.
    function port(name, axis, zc, rIn, wall, len, flangeOd, flangeT) {
      const sub = new THREE.Group();
      const start = R + w - 2;
      const t = tube(rIn, rIn + wall, R + len - start, steel);
      t.position.y = start;
      sub.add(t);
      const f = tube(rIn, flangeOd / 2, flangeT, flangeMat);
      f.position.y = R + len - flangeT;
      sub.add(f);
      // Rotate the +y-pointing port to the CAD axis: +x (pump) or -y CAD = +z three (gauge).
      if (axis === 'x') sub.rotation.z = -Math.PI / 2; else sub.rotation.x = Math.PI / 2;
      sub.position.y = zc;
      sub.name = name;
      group.add(sub);
    }

    add(tube(R, R + w, H - g.lid_flange_thickness, steel), 'body');
    add(new THREE.Mesh(new THREE.CylinderGeometry(R + w, R + w, g.bottom_thickness, seg), steel), 'body_bottom',
      0, -g.bottom_thickness / 2);
    add(tube(R, g.lid_flange_od / 2, g.lid_flange_thickness, flangeMat), 'lid_flange', 0, H - g.lid_flange_thickness);
    add(new THREE.Mesh(new THREE.CylinderGeometry(g.lid_flange_od / 2, g.lid_flange_od / 2, g.lid_thickness, seg), lidMat),
      'lid', 0, H + g.lid_thickness / 2);

    port('pump_port', 'x', g.pump_port_z, g.pump_port_d / 2, g.pump_port_wall, g.pump_port_length,
      g.pump_flange_od, g.pump_flange_thickness);
    port('gauge_port', 'y', g.gauge_port_z, g.gauge_port_d / 2, g.gauge_port_wall, g.gauge_port_length,
      g.gauge_flange_od, g.gauge_flange_thickness);

    const x0 = R + g.pump_port_length;
    const gl = g.gate_valve_length; const gh = g.gate_valve_height;
    add(new THREE.Mesh(new THREE.BoxGeometry(gl, gh, g.gate_valve_width), valveMat), 'gate_valve',
      x0 + gl / 2, g.pump_port_z - 0.35 * gh + gh / 2, 0);
    const pipe = new THREE.Group();
    const pl = g.pump_pipe_length; const rp = g.pump_port_d / 2;
    pipe.add(tube(rp, rp + g.pump_port_wall, pl, steel));
    const f1 = tube(rp, g.pump_flange_od / 2, g.pump_flange_thickness, flangeMat);
    const f2 = tube(rp, g.pump_flange_od / 2, g.pump_flange_thickness, flangeMat);
    f2.position.y = pl - g.pump_flange_thickness;
    pipe.add(f1, f2);
    pipe.rotation.z = -Math.PI / 2;
    pipe.position.set(x0 + gl, g.pump_port_z, 0);
    pipe.name = 'pump_pipe';
    group.add(pipe);

    const gauge = new THREE.Mesh(new THREE.CylinderGeometry(g.gauge_d / 2, g.gauge_d / 2, g.gauge_length, 48), gaugeMat);
    gauge.rotation.x = Math.PI / 2;
    add(gauge, 'gauge', 0, g.gauge_port_z, R + g.gauge_port_length + g.gauge_length / 2);

    for (let i = 0; i < g.feet_count; i++) {
      const a = 2 * Math.PI * i / g.feet_count + Math.PI / 2;
      const foot = new THREE.Mesh(new THREE.CylinderGeometry(g.foot_d / 2, g.foot_d / 2, g.foot_height, 32), rubber);
      // CAD (x, y) = 0.7R (cos a, sin a) -> three (x, -y)
      add(foot, 'feet', 0.7 * R * Math.cos(a), -g.bottom_thickness - g.foot_height / 2, -0.7 * R * Math.sin(a));
    }
    return group;
  }

  const api = { stubVolumeMm3, innerVolume, wallArea, pumpLine, buildModel };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.VLDChamber = api;
})(typeof self !== 'undefined' ? self : this);
