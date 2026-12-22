import * as T from "three";
export function mount(host, replayButton) {
  const scene = new T.Scene(),
    camera = new T.OrthographicCamera(-6, 6, 4, -4, 0.1, 90);
  const r = new T.WebGLRenderer({
    antialias: true,
    alpha: true,
    preserveDrawingBuffer: false,
  });
  r.shadowMap.enabled = true;
  r.shadowMap.type = T.PCFSoftShadowMap;
  r.setPixelRatio(Math.min(devicePixelRatio, 1.7));
  host.appendChild(r.domElement);
  const g = (parent, x = 0, y = 0, z = 0) => {
    let a = new T.Group();
    parent.add(a);
    a.position.set(x, y, z);
    return a;
  };
  const world = g(scene),
    model = g(world),
    stars = g(world),
    props = [],
    leaves = [],
    flips = [],
    trees = [],
    bits = [];
  let materials = new Map();
  function mat(c) {
    if (typeof c !== "string") return c;
    if (!materials.has(c))
      materials.set(
        c,
        new T.MeshStandardMaterial({
          color: c,
          roughness: 0.7,
          side: T.DoubleSide,
        }),
      );
    return materials.get(c);
  }
  const ink = "#073f3c",
    green = "#00846c",
    mid = "#1eb290",
    gold = "#ffb312",
    butter = "#ffdf56",
    paper = "#fff9df",
    cream = "#ffeab1",
    peach = "#ff744a",
    blue = "#57cdd8";
  function mesh(p, geo, c, x = 0, y = 0, z = 0) {
    let m = new T.Mesh(geo, mat(c));
    p.add(m);
    m.position.set(x, y, z);
    m.castShadow = m.receiveShadow = true;
    return m;
  }
  const box = (p, w, h, d, c, x, y, z) =>
    mesh(p, new T.BoxGeometry(w, h, d), c, x, y, z);
  const cyl = (p, a, b, h, c, x, y, z, n = 36) =>
    mesh(p, new T.CylinderGeometry(a, b, h, n), c, x, y, z);
  const ball = (p, a, c, x, y, z) =>
    mesh(p, new T.SphereGeometry(a, 28, 18), c, x, y, z);
  const vec = (a) => new T.Vector3(...a);
  function tube(p, pts, d, c) {
    return mesh(
      p,
      new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(vec)), 40, d, 7, false),
      c,
    );
  }
  function extr(p, s, h, c, b = 0.015) {
    return mesh(
      p,
      new T.ExtrudeGeometry(s, {
        depth: h,
        bevelSize: b,
        bevelThickness: b,
        bevelSegments: 2,
        curveSegments: 16,
      }),
      c,
    );
  }
  function flat(p, s, h, c, y) {
    let m = extr(p, s, h, c, 0.018);
    m.rotation.x = -Math.PI / 2;
    m.position.y = y;
    return m;
  }
  function pop(p, x, y, z, t) {
    let a = g(p, x, y, z);
    props.push([a, t]);
    return a;
  }
  const sky = new T.HemisphereLight(0xfffcf2, 0xd4efec, 1.85);
  scene.add(sky);
  const starLight = new T.MeshStandardMaterial({
    color: 0xffcb38,
    roughness: 0.55,
  });
  const windows = new T.MeshStandardMaterial({ color: ink });
  const halo = document.createElement("canvas");
  halo.width = halo.height = 64;
  const ctx = halo.getContext("2d");
  const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32);
  gradient.addColorStop(0, "#ffe795d9");
  gradient.addColorStop(0.34, "#ffd55b54");
  gradient.addColorStop(1, "#ffcd4900");
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, 64, 64);
  const texture = new T.CanvasTexture(halo);
  const glow = new T.SpriteMaterial({
    map: texture,
    transparent: true,
    depthWrite: false,
    blending: T.AdditiveBlending,
  });

  let sun = new T.DirectionalLight(0xfff2d9, 2.55);
  sun.position.set(-5, 10, 5);
  scene.add(sun);
  sun.castShadow = true;
  sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, {
    left: -7,
    right: 7,
    bottom: -7,
    top: 7,
    near: 0.2,
    far: 32,
  });
  sun.shadow.bias = -0.00032;
  sun.shadow.normalBias = 0.025;
  sun.shadow.camera.updateProjectionMatrix();
  let rim = new T.DirectionalLight(0xfffadb, 1.35);
  rim.position.set(4, 4, -6);
  scene.add(rim);
  camera.position.set(6, 8.8, 20);
  camera.lookAt(0, 1.23, 0);
  let floor = mesh(
    scene,
    new T.PlaneGeometry(50, 50),
    new T.ShadowMaterial({ opacity: 0.14 }),
    0,
    -0.53,
    0,
  );
  floor.rotation.x = -Math.PI / 2;
  floor.castShadow = false;
  function page(p, w, d, y, h, c) {
    let s = new T.Shape();
    s.moveTo(0, 0);
    s.bezierCurveTo(0.82, 0.38, 2.22, 0.29, w, 0.07);
    s.lineTo(w, 0.07 - h);
    s.bezierCurveTo(2.22, 0.29 - h, 0.82, 0.38 - h, 0, -h);
    s.closePath();
    let m = extr(p, s, d, c, 0.018);
    m.position.set(0, y, -d / 2);
    return m;
  }
  function star(p, x, y, z, size, c, n = 5) {
    let s = new T.Shape();
    for (let i = 0; i < n * 2; i++) {
      let a = (i * Math.PI) / n,
        b = size * (i % 2 ? (n === 4 ? 0.32 : 0.52) : 1);
      s[i ? "lineTo" : "moveTo"](Math.sin(a) * b, Math.cos(a) * b);
    }
    s.closePath();
    let m = extr(p, s, 0.075, n === 4 ? starLight : c, size * 0.085);
    if (n === 4) {
      const light = new T.Sprite(glow);
      light.scale.setScalar(size * 5);
      m.add(light);
    }
    m.position.set(x, y, z);
    return m;
  }
  for (let side of [-1, 1]) {
    let a = g(model);
    a.scale.x = side;
    leaves.push(a);
    page(a, 4.22, 5.5, -0.35, 0.12, ink);
    page(a, 4.2, 5.46, -0.31, 0.06, green);
    for (let j = 0; j < 6; j++)
      page(
        a,
        4.03 - j * 0.012,
        5.17 - j * 0.012,
        -0.285 + j * 0.057,
        0.036,
        [cream, paper, "#f2d398", paper, "#ffe1a1", paper][j],
      );
    let flap = g(model);
    flap.scale.x = side;
    flips.push(flap);
    page(flap, 3.93, 5.07, 0.068, 0.022, "#fff6d9");
    if (side > 0) {
      let badge = g(a, 2, -0.21, 0.06);
      star(badge, 0, 0, 0, 0.68, gold).rotation.x = Math.PI / 2;
      badge.position.y = -0.305;
      let ring = mesh(badge, new T.TorusGeometry(1.04, 0.026, 8, 56), gold);
      ring.rotation.x = Math.PI / 2;
    }
  }
  cyl(model, 0.25, 0.25, 5.5, ink, 0, -0.22, 0).rotation.x = Math.PI / 2;
  let ribbon = g(leaves[1], 1.05, 0.23, 2.42);
  box(ribbon, 0.5, 0.04, 0.75, peach, 0, 0, 0);
  let rs = new T.Shape();
  rs.moveTo(-0.25, 0);
  rs.lineTo(0.25, 0);
  rs.lineTo(0.25, -0.95);
  rs.lineTo(0, -0.76);
  rs.lineTo(-0.25, -0.95);
  rs.closePath();
  extr(ribbon, rs, 0.026, peach).position.z = 0.36;
  for (let side of [-1, 1]) {
    let patch = pop(model, 0, 0.26, 0, 0.75);
    patch.scale.x = side;
    let s = new T.Shape();
    s.moveTo(0.06, 1.65);
    s.bezierCurveTo(1, 2.38, 3.56, 2.34, 3.65, 0.87);
    s.bezierCurveTo(3.7, -0.02, 3.25, -1.4, 2.4, -1.42);
    s.bezierCurveTo(1.2, -1.49, 0.69, -2, 0.06, -1.45);
    s.closePath();
    flat(patch, s, 0.13, "#209170", -0.05);
    flat(patch, s, 0.05, "#86d68a", 0.09);
  }
  let stream = pop(model, -0.02, 0.415, 0, 0.89);
  let river = new T.Shape();
  river.moveTo(-1.8, 1.95);
  river.bezierCurveTo(-0.1, 0.7, -2, 0.31, -1.44, -0.21);
  river.bezierCurveTo(-0.85, -0.74, 0.18, -0.51, 0.64, -1.66);
  river.lineTo(-0.05, -1.62);
  river.bezierCurveTo(-0.89, -0.76, -2.7, -0.9, -2.26, 0.2);
  river.bezierCurveTo(-1.9, 0.83, -1.14, 1.31, -2.39, 1.94);
  river.closePath();
  flat(stream, river, 0.025, blue, 0);
  let bridge = pop(model, -1.71, 0.46, 0.12, 1.15);
  bridge.rotation.y = 0.32;
  for (let i = 0; i <= 10; i++) {
    let x = (i - 5) / 5;
    let plank = box(
      bridge,
      0.16,
      0.09,
      0.73,
      "#ffbc52",
      x * 0.86,
      0.21 * (1 - x * x),
      0,
    );
    plank.rotation.z = -x * 0.43;
    if (i % 2 === 0)
      for (let z of [-0.33, 0.33])
        cyl(
          bridge,
          0.033,
          0.04,
          0.38,
          peach,
          x * 0.86,
          0.13 + 0.21 * (1 - x * x),
          z,
          9,
        );
  }
  for (let z of [-0.33, 0.33])
    tube(
      bridge,
      [
        [-0.86, 0.32, z],
        [0, 0.54, z],
        [0.86, 0.32, z],
      ],
      0.037,
      peach,
    );
  function pine(x, z, h, k) {
    let p = pop(model, x, 0.39, z, k);
    trees.push(p);
    cyl(p, 0.05, 0.07, 0.36, "#845030", 0, 0.18, 0, 7);
    for (let j = 0; j < 3; j++) {
      let cone = cyl(
        p,
        0.012,
        h * (0.26 - 0.036 * j),
        h * 0.51,
        [ink, green, mid, "#47bc6d"][(x > 2.7 ? 1 : 0) + j],
        0,
        0.14 + h * (0.29 + 0.205 * j),
        0,
        9,
      );
      cone.rotation.y = j * 0.17;
    }
  }
  [
    [-3.15, -0.53, 1.5],
    [-2.75, -1.29, 1.87],
    [-3.01, 0.77, 0.86],
    [-2.64, 1.1, 0.64],
    [-0.55, -1.1, 1.43],
    [-0.15, -1.46, 1.06],
    [2.91, -0.95, 1.65],
    [3.17, -0.24, 1.09],
    [2.94, 0.53, 0.79],
    [2.44, 0.79, 0.58],
    [-0.63, 0.55, 0.7],
  ].forEach(([x, z, h], i) => pine(x, z, h, 0.89 + i * 0.061));
  let dome = pop(model, 1.34, 0.435, -0.5, 1.02);
  for (let [r1, r2, h, y, c] of [
    [1.24, 1.26, 0.16, 0.08, ink],
    [1.14, 1.16, 0.14, 0.22, cream],
    [1.02, 1.02, 1.08, 0.83, paper],
    [1.08, 1.08, 0.1, 1.33, gold],
    [1.17, 1.17, 0.13, 1.45, ink],
    [1.11, 1.11, 0.09, 1.55, mid],
  ])
    cyl(dome, r1, r2, h, c, 0, y, 0);
  for (let i = 0; i < 14; i++) {
    let a = g(dome);
    a.rotation.y = (i * Math.PI) / 7;
    let w = i ? 0.21 : 0.39,
      h = i ? 0.45 : 0.77;
    box(a, w, h, 0.05, i ? windows : ink, 0, 0.71, 1.017);
    cyl(
      a,
      w / 2,
      w / 2,
      0.055,
      i ? windows : ink,
      0,
      0.71 + h / 2,
      1.017,
    ).rotation.x = Math.PI / 2;
    box(a, 0.04, h, 0.05, gold, 0, 0.71, 1.028);
  }
  for (let j = 0; j < 4; j++)
    box(dome, 0.86, 0.09, 0.22, cream, 0, 0.26 - j * 0.07, 1.1 + j * 0.19);
  let cap = g(dome, 0, 1.58, 0);
  mesh(
    cap,
    new T.SphereGeometry(1.078, 48, 22, 0, Math.PI * 2, 0, Math.PI / 2),
    green,
  );
  for (let j = 0; j < 12; j++) {
    let arch = g(cap);
    arch.rotation.y = (j * Math.PI) / 6;
    tube(
      arch,
      Array.from({ length: 10 }, (_, i) => [
        Math.cos((i * Math.PI) / 18) * 1.08,
        Math.sin((i * Math.PI) / 18) * 1.08,
        0,
      ]),
      0.023,
      "#59c7a5",
    );
  }
  cyl(cap, 0.15, 0.25, 0.14, gold, 0, 1.086, 0);
  let scope = g(cap, 0, 0, 0);
  scope.rotation.order = "YXZ";
  scope.rotation.y = 1.25;
  scope.rotation.x = 1.04;
  for (let [t, b, h, y, c] of [
    [0.39, 0.25, 1.75, 1.43, gold],
    [0.35, 0.35, 0.12, 1.48, ink],
    [0.44, 0.44, 0.22, 2.22, ink],
    [0.45, 0.45, 0.075, 2.36, butter],
    [0.37, 0.37, 0.05, 2.42, "#0a3443"],
    [0.289, 0.289, 0.06, 2.44, "#208795"],
  ])
    cyl(scope, t, b, h, c, 0, y, 0);
  ball(scope, 0.072, "white", 0.11, 2.47, 0.1);
  let sat = pop(model, -2.16, 2.93, -0.55, 1.46);
  sat.rotation.z = 0.39;
  ball(sat, 0.592, gold, 0, 0, 0);
  for (let [a, b, c] of [
    [0.73, 1.03, butter],
    [1.07, 1.12, peach],
  ])
    mesh(sat, new T.RingGeometry(a, b, 60), c).rotation.x = -Math.PI / 2;
  for (let y of [-0.18, 0.12, 0.21])
    cyl(
      sat,
      Math.sqrt(0.36 - y * y),
      Math.sqrt(0.36 - y * y),
      0.05,
      butter,
      0,
      y,
      0,
    );
  const comet = g(stars);
  let orbit = (t) => [
    -3.96 * Math.cos(t * 3.25) + 0.2,
    1.3 + 2.93 * Math.sin(t * 2.25),
    0.4 + Math.cos(t * 4.46) * 1.77,
  ];
  let path = new T.CatmullRomCurve3(
    Array.from({ length: 40 }, (_, j) => vec(orbit(j / 39))),
  );
  const line = new T.Line(
    new T.BufferGeometry().setFromPoints(path.getPoints(120)),
    new T.LineDashedMaterial({
      color: 0x368775,
      dashSize: 0.096,
      gapSize: 0.095,
      transparent: true,
      opacity: 0.62,
    }),
  );
  line.computeLineDistances();
  stars.add(line);
  star(comet, 0, 0, 0, 0.32, butter);
  for (let [x, y, z, d] of [
    [-3.73, 2.49, 0, 0.18],
    [-0.79, 3.28, 0.28, 0.2],
    [3.94, 2.16, 0.1, 0.19],
    [0.22, 3.71, -1, 0.13],
    [3.49, 3.62, -0.9, 0.12],
    [-1.7, 1.73, 0.05, 0.13],
  ]) {
    let a = pop(model, x, y, z, 1.56 + (x + 4) * 0.05);
    star(a, 0, 0, 0, d, gold, 4);
    bits.push(a);
  }
  for (let [x, z] of [
    [-2.36, 1.14],
    [2.04, 1.02],
    [-0.49, 0.15],
    [3.39, -0.8],
    [-3.4, 0.14],
  ]) {
    let p = pop(model, x, 0.44, z, 1.48);
    for (let i = 0; i < 4; i++)
      ball(
        p,
        0.085,
        i % 2 ? butter : paper,
        Math.sin(i * 5) * 0.15,
        0.064 + Math.cos(i) * 0.05,
        i * 0.056,
      );
  }
  let clouds = [];
  for (let [x, y, z, size] of [
    [-3.86, 2.1, -1.8, 0.72],
    [3.46, 2.4, -2.3, 0.67],
    [-0.25, 2.38, -2.4, 0.46],
  ]) {
    let p = pop(model, x, y, z, 1.24);
    clouds.push([p, x]);
    for (let j = -1; j <= 1; j++) {
      let b = ball(
        p,
        (j ? 0.36 : 0.52) * size,
        "#fffefa",
        j * 0.42 * size,
        j ? 0 : 0.14 * size,
        0,
      );
      b.scale.y = 0.7;
      b.castShadow = false;
    }
  }
  const clamp = (x) => Math.max(0, Math.min(1, x)),
    ease = (t) => t * t * (3 - 2 * t),
    out = (t) => 1 - (1 - t) ** 3,
    back = (t) => 1 + 2.36 * (t - 1) ** 3 + 1.36 * (t - 1) ** 2;
  let dx = 0,
    dy = 0;
  function draw(t) {
    let open = ease(clamp((t - 0.09) / 0.97));
    model.rotation.y = -0.73 * (1 - open) + dx * 0.24;
    stars.rotation.y = model.rotation.y;
    world.rotation.x = dy * 0.077;
    world.position.y = -(1 - open) * 0.39;
    leaves.forEach((p, j) => {
      p.rotation.z = (j ? 1 : -1) * (1 - open) * 1.45;
    });
    flips.forEach((p, j) => {
      p.rotation.z =
        (j ? 1 : -1) * 1.43 * (1 - ease(clamp((t - 0.22 - j * 0.08) / 0.96)));
    });
    for (let [p, d] of props) {
      let f = back(clamp((t - d) / 0.71));
      p.scale.y = Math.max(0.001, f);
      p.visible = f > 0.01;
      if (d > 1.18) p.scale.x = p.scale.z = f;
    }
    for (let [p, x] of clouds) p.position.x = x + 0.095 * Math.sin(t + x);
    bits.forEach((p, j) => (p.rotation.y = 0.22 + Math.sin(t * 2 + j) * 0.44));
    sat.position.y = 2.94 + 0.07 * Math.sin(t * 2);
    cap.rotation.y =
      -1.28 * (1 - ease(clamp((t - 1.19) / 1.06))) + 0.08 * Math.sin(t - 2.6);
    let z = ease(clamp((t - 1.32) / 1.46));
    line.geometry.setDrawRange(0, Math.round(121 * z));
    comet.position.copy(path.getPoint(z));
    comet.scale.setScalar(
      Math.min(1, z * 14) *
        (1 + 0.4 * Math.sin(Math.PI * clamp((t - 2.73) / 0.38))),
    );
    comet.rotation.y = 0.24 + Math.PI * 2 * z;
    r.render(scene, camera);
  }
  let start = performance.now(),
    reduce = matchMedia("(prefers-reduced-motion: reduce)"),
    raf,
    manual = false,
    last = 0;
  function frame(now) {
    let t = (now - start) / 1000;
    if (document.hidden) return;
    if (now - last > 15 || t > 3.15) {
      draw(t);
      last = now;
    }
    if (t < 3.15) raf = requestAnimationFrame(frame);
  }
  function replay() {
    cancelAnimationFrame(raf);
    start = performance.now();
    last = 0;
    dx = dy = 0;
    if (reduce.matches || manual) draw(3.16);
    else raf = requestAnimationFrame(frame);
  }
  function resize() {
    let w = host.clientWidth,
      h = host.clientHeight,
      unit = Math.max(5.32, (3.37 * w) / h);
    camera.left = -unit;
    camera.right = unit;
    camera.top = (unit * h) / w;
    camera.bottom = -camera.top;
    camera.updateProjectionMatrix();
    r.setSize(w, h);
    draw(3.16);
  }
  function lightScene() {
    const night = document.documentElement.dataset.theme === "dark";
    glow.visible = night;
    starLight.emissive.setHex(night ? 0xff9900 : 0);
    windows.emissive.setHex(night ? 0xffa730 : 0);
    sky.color.setHex(night ? 0xbfddff : 0xfffcf2);
    sky.intensity = night ? 1.14 : 1.85;
    sun.intensity = night ? 1.65 : 2.55;
    rim.color.setHex(night ? 0x91efff : 0xfffadb);
    rim.intensity = night ? 2.4 : 1.35;
  }
  lightScene();
  const themeWatch = new MutationObserver(() => {
    lightScene();
    draw(3.16);
  });
  themeWatch.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  resize();
  const observer = new ResizeObserver(() => {
    if (
      host.clientWidth !== r.domElement.clientWidth ||
      host.clientHeight !== r.domElement.clientHeight
    )
      resize();
  });
  observer.observe(host);
  replayButton.onclick = replay;
  host.onpointermove = (e) => {
    if (reduce.matches || performance.now() - start < 3200) return;
    let b = host.getBoundingClientRect();
    dx = (e.clientX - b.left) / b.width - 0.5;
    dy = (e.clientY - b.top) / b.height - 0.5;
    draw(3.16);
  };
  host.onpointerleave = () => {
    if (dx || dy) {
      dx = dy = 0;
      draw(3.16);
    }
  };
  const visible = () => {
    if (!document.hidden) draw(3.16);
  };
  document.addEventListener("visibilitychange", visible);
  replay();
  host.classList.add("ready");

  return () => {
    cancelAnimationFrame(raf);
    themeWatch.disconnect();
    texture.dispose();
    observer.disconnect();
    document.removeEventListener("visibilitychange", visible);
    host.onpointerleave = host.onpointermove = replayButton.onclick = null;
    scene.traverse((m) => {
      m.geometry?.dispose();
      m.material?.dispose();
    });
    sun.shadow.dispose();
    r.dispose();
    r.forceContextLoss();
    r.domElement.remove();
    host.classList.remove("ready");
  };
}
