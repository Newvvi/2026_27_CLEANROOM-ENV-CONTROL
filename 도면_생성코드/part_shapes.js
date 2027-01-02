/* 부품의 실물 모양 (3D 페이지가 써요)
   만든 사람: 임건우 (ygw2357) · 가져온 곳: github.com/ygw2357/cleanroom-cad-studio 의 js/geometry.js, 커밋 653ce7a (2026-12-30에 가져옴)
   모양을 만드는 함수는 원본 그대로 옮겼어요. 팬의 바람 화살표와 누름용 상자만 뺐어요.
   우리가 붙인 것은 맨 아래 "우리 3D와 잇기"예요. 크기 단위는 cm이고, 그림은 코드가 그려서 인터넷 없이도 보여요. */
var PartShapes = (function () {
  'use strict';

  function makeStandardMat(color, opts, clippingPlanes) {
    opts = opts || {};
    var opacity = opts.opacity !== undefined ? opts.opacity : 1;
    var transparent = opacity < 0.999 || Boolean(opts.transparent);
    var params = {
      color: new THREE.Color(color),
      metalness: opts.metalness !== undefined ? opts.metalness : 0.1,
      roughness: opts.roughness !== undefined ? opts.roughness : 0.55,
      transparent: transparent,
      opacity: opacity,
      clippingPlanes: clippingPlanes || [],
      clipShadows: true,
      side: opts.side !== undefined ? opts.side : (transparent ? THREE.DoubleSide : THREE.FrontSide)
    };
    if (transparent) params.depthWrite = false;
    if (opts.map) params.map = opts.map;
    if (opts.alphaTest) params.alphaTest = opts.alphaTest;
    if (opts.emissive) {
      params.emissive = new THREE.Color(opts.emissive);
      params.emissiveIntensity = opts.emissiveIntensity !== undefined ? opts.emissiveIntensity : 0.25;
    }
    return new THREE.MeshStandardMaterial(params);
  }

  function addEdges(parent, geometry, color, opacity, threshold, clippingPlanes) {
    var eGeo = new THREE.EdgesGeometry(geometry, threshold !== undefined ? threshold : 25);
    var eMat = new THREE.LineBasicMaterial({
      color: new THREE.Color(color),
      transparent: opacity < 1,
      opacity: opacity,
      clippingPlanes: clippingPlanes || []
    });
    var lines = new THREE.LineSegments(eGeo, eMat);
    lines.userData.isEdge = true;
    parent.add(lines);
    return lines;
  }

  function boxMesh(w, h, d, color, opts, clippingPlanes) {
    var geo = new THREE.BoxGeometry(Math.max(0.05, w), Math.max(0.05, h), Math.max(0.05, d));
    var mat = makeStandardMat(color, opts, clippingPlanes);
    var mesh = new THREE.Mesh(geo, mat);
    mesh.castShadow = !mat.transparent;
    mesh.receiveShadow = true;
    return mesh;
  }

  function cylMesh(rTop, rBot, h, segs, color, opts, clippingPlanes) {
    var geo = new THREE.CylinderGeometry(Math.max(0.02, rTop), Math.max(0.02, rBot), Math.max(0.05, h), segs || 20);
    var mat = makeStandardMat(color, opts, clippingPlanes);
    var mesh = new THREE.Mesh(geo, mat);
    mesh.castShadow = !mat.transparent;
    mesh.receiveShadow = true;
    return mesh;
  }

  var _fanHubTex = null;

  function getFanHubTexture() {
    if (_fanHubTex) return _fanHubTex;
    var S = 256;
    var cv = document.createElement('canvas'); cv.width = S; cv.height = S;
    var ctx = cv.getContext('2d');
    ctx.fillStyle = '#181c22'; ctx.fillRect(0, 0, S, S);
    ctx.strokeStyle = '#334155'; ctx.lineWidth = 6;
    ctx.beginPath(); ctx.arc(S / 2, S / 2, S * 0.44, 0, Math.PI * 2); ctx.stroke();
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 44px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('ARCTIC', S / 2, S * 0.44);
    ctx.fillStyle = '#94a3b8'; ctx.font = 'bold 26px sans-serif';
    ctx.fillText('P12 Pro', S / 2, S * 0.62);
    _fanHubTex = makeSharedCanvasTex(cv);
    return _fanHubTex;
  }

  function buildFan(item, group, clippingPlanes) {
    var w = Math.max(3, item.sx);
    var h = Math.max(0.8, item.sy);
    var d = Math.max(3, item.sz);
    var dia = Math.min(w, d);
    var rOuter = dia * 0.46;
    var rHub = dia * 0.175;
    var isP12 = (item.kind === 'fan_120');

    // Outer frame with rounded corners, central circular bore, and 4 mounting holes
    var shape = new THREE.Shape();
    var rCorner = dia * 0.06;
    shape.moveTo(-w / 2 + rCorner, -d / 2);
    shape.lineTo( w / 2 - rCorner, -d / 2);
    shape.quadraticCurveTo(w / 2, -d / 2, w / 2, -d / 2 + rCorner);
    shape.lineTo( w / 2,  d / 2 - rCorner);
    shape.quadraticCurveTo(w / 2,  d / 2, w / 2 - rCorner,  d / 2);
    shape.lineTo(-w / 2 + rCorner,  d / 2);
    shape.quadraticCurveTo(-w / 2,  d / 2, -w / 2,  d / 2 - rCorner);
    shape.lineTo(-w / 2, -d / 2 + rCorner);
    shape.quadraticCurveTo(-w / 2, -d / 2, -w / 2 + rCorner, -d / 2);

    var hole = new THREE.Path();
    hole.absarc(0, 0, rOuter, 0, Math.PI * 2, true);
    shape.holes.push(hole);

    var mhOff = dia * 0.435;
    var mhR = Math.max(0.18, dia * 0.018);
    [[-mhOff, -mhOff], [mhOff, -mhOff], [-mhOff, mhOff], [mhOff, mhOff]].forEach(function (mp) {
      var mh = new THREE.Path();
      mh.absarc(mp[0], mp[1], mhR, 0, Math.PI * 2, true);
      shape.holes.push(mh);
    });

    var frameGeo = new THREE.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false, curveSegments: 24 });
    frameGeo.translate(0, 0, -h / 2);
    frameGeo.rotateX(-Math.PI / 2);
    var frameMat = makeStandardMat(isP12 ? '#1C1F24' : '#252930', { roughness: 0.56, metalness: 0.14 }, clippingPlanes);
    var frame = new THREE.Mesh(frameGeo, frameMat);
    frame.castShadow = true;
    frame.receiveShadow = true;
    group.add(frame);
    addEdges(group, frameGeo, '#3f4650', 0.42, 28, clippingPlanes);

    // 4 rear radial stator struts
    for (var si = 0; si < 2; si++) {
      var strut = boxMesh(rOuter * 1.98, Math.max(0.12, h * 0.14), dia * 0.025, '#181b20', { roughness: 0.6 }, clippingPlanes);
      strut.position.y = -h * 0.36;
      strut.rotation.y = si * Math.PI / 2;
      group.add(strut);
    }

    // Hub + ARCTIC cap for P12 Pro
    var hub = cylMesh(rHub, rHub, h * 0.72, 24, '#181c22', { roughness: 0.42, metalness: 0.22 }, clippingPlanes);
    group.add(hub);
    if (isP12) {
      var cap = new THREE.Mesh(
        new THREE.CircleGeometry(rHub * 0.94, 24),
        makeStandardMat('#ffffff', { map: getFanHubTexture(), roughness: 0.38 }, clippingPlanes)
      );
      cap.rotation.x = -Math.PI / 2;
      cap.position.y = h * 0.365;
      group.add(cap);
    }

    // Blades (5 swept blades + outer pressure ring for P12 Pro; 7 for 80mm axial)
    var bladeCount = isP12 ? 5 : 7;
    var bladeLen = (rOuter - rHub) * 0.92;
    var bladeW = dia * (isP12 ? 0.22 : 0.16);
    var bladeMat = makeStandardMat(isP12 ? '#2b3038' : '#323842', { roughness: 0.42, metalness: 0.18 }, clippingPlanes);
    for (var i = 0; i < bladeCount; i++) {
      var ang = (i / bladeCount) * Math.PI * 2;
      var pivot = new THREE.Group();
      pivot.rotation.y = ang;
      var bGeo = new THREE.BoxGeometry(bladeLen, Math.max(0.12, h * 0.10), bladeW);
      var bMesh = new THREE.Mesh(bGeo, bladeMat);
      bMesh.position.set(rHub + bladeLen * 0.46, 0, 0);
      bMesh.rotation.x = 0.56;
      pivot.add(bMesh);
      group.add(pivot);
    }
    if (isP12) {
      var ring = new THREE.Mesh(
        new THREE.TorusGeometry(rOuter * 0.91, Math.max(0.08, dia * 0.012), 8, 32),
        makeStandardMat('#2d333b', { roughness: 0.48, metalness: 0.16 }, clippingPlanes)
      );
      ring.rotation.x = Math.PI / 2;
      ring.position.y = h * 0.04;
      group.add(ring);
    }

    // Side cable stub
    var cable = boxMesh(dia * 0.08, Math.max(0.16, h * 0.18), dia * 0.08, '#181c22', { roughness: 0.7 }, clippingPlanes);
    cable.position.set(0, -h * 0.15, d / 2 + dia * 0.04);
    group.add(cable);
  }

  var _hepaFiberTex  = null;

  var _hepaBumpTex   = null;

  function getHepaFiberTexture() {
    if (_hepaFiberTex) return _hepaFiberTex;
    var S = 256;
    var canvas = document.createElement('canvas');
    canvas.width = S;
    canvas.height = S;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#f3f5f8';
    ctx.fillRect(0, 0, S, S);
    // Deterministic seeded PRNG for repeatable offline non-woven melt-blown fibers
    var seed = 4219;
    function rnd() {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    }
    // Fine papery speckles
    for (var p = 0; p < 1800; p++) {
      var px = rnd() * S, py = rnd() * S;
      var v = 228 + Math.floor(rnd() * 24);
      ctx.fillStyle = 'rgb(' + v + ',' + (v + 1) + ',' + (v + 3) + ')';
      ctx.fillRect(px, py, 1.5, 1.5);
    }
    // Ultra-thin overlapping melt-blown micro-fibers (tileable wrap)
    ctx.lineCap = 'round';
    for (var f = 0; f < 460; f++) {
      var x0 = rnd() * S, y0 = rnd() * S;
      var ang = rnd() * Math.PI * 2;
      var len = 10 + rnd() * 24;
      var x1 = x0 + Math.cos(ang) * len;
      var y1 = y0 + Math.sin(ang) * len;
      var c = rnd();
      ctx.strokeStyle = c < 0.35 ? 'rgba(255,255,255,0.65)' : (c < 0.7 ? 'rgba(222,228,236,0.55)' : 'rgba(210,217,227,0.45)');
      ctx.lineWidth = 0.6 + rnd() * 0.9;
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
    }
    var tex = makeSharedCanvasTex(canvas);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    _hepaFiberTex = tex;
    return _hepaFiberTex;
  }

  function getHepaFiberBumpTexture() {
    if (_hepaBumpTex) return _hepaBumpTex;
    var S = 256;
    var canvas = document.createElement('canvas');
    canvas.width = S;
    canvas.height = S;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#808080';
    ctx.fillRect(0, 0, S, S);
    var seed = 8831;
    function rnd() {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    }
    for (var p = 0; p < 2200; p++) {
      var v = 90 + Math.floor(rnd() * 80);
      ctx.fillStyle = 'rgb(' + v + ',' + v + ',' + v + ')';
      ctx.fillRect(rnd() * S, rnd() * S, 1.8, 1.8);
    }
    for (var f = 0; f < 360; f++) {
      var x0 = rnd() * S, y0 = rnd() * S;
      var ang = rnd() * Math.PI * 2;
      var len = 8 + rnd() * 20;
      var v2 = 105 + Math.floor(rnd() * 75);
      ctx.strokeStyle = 'rgba(' + v2 + ',' + v2 + ',' + v2 + ',0.55)';
      ctx.lineWidth = 0.8 + rnd() * 0.8;
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x0 + Math.cos(ang) * len, y0 + Math.sin(ang) * len); ctx.stroke();
    }
    var tex = makeSharedCanvasTex(canvas);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    _hepaBumpTex = tex;
    return _hepaBumpTex;
  }

  function buildHepaFilter(item, group, clippingPlanes) {
    // Frameless mini-pleat HEPA filter (default real-world 300 × 400 × 10 mm, horizontal airflow pose)
    var w = Math.max(1.0, Number(item.sx) || 30);
    var h = Math.max(0.2, Number(item.sy) || 1.0);
    var d = Math.max(1.0, Number(item.sz) || 40);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    // Preserve real ~4.0 mm peak-to-peak pitch dynamically so cutting/resizing never stretches pleats
    var pleatCount = Math.max(8, Math.min(130, Math.round(d / 0.40)));
    var hp = d / (2 * pleatCount); // half-pleat step along Z
    var dySheet = Math.min(h * 0.28, Math.max(0.06, h * 0.22)); // ~0.55 mm true perpendicular paper wall at h=1 cm
    var segLen = Math.sqrt(hp * hp + (h - dySheet) * (h - dySheet));

    var pos = [];
    var uvs = [];
    var col = [];

    function pushVert(x, y, z, u, v, r, g, b) {
      pos.push(x, y, z);
      uvs.push(u, v);
      col.push(r, g, b);
    }

    function pushTri(a, b, c) {
      pushVert(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7]);
      pushVert(b[0], b[1], b[2], b[3], b[4], b[5], b[6], b[7]);
      pushVert(c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7]);
    }

    var x0 = -w / 2, x1 = w / 2;
    var u0 = x0 / 6.0, u1 = x1 / 6.0;

    // Subtle cool-gray valley AO ensures crisp pleat legibility even on the bright light-theme background
    var cPeak   = [0.97, 0.975, 0.985];
    var cValley = [0.70, 0.74,  0.80];
    var cEdgePk = [0.92, 0.935, 0.955];
    var cEdgeVl = [0.74, 0.78,  0.83];

    var totalSteps = 2 * pleatCount;
    for (var k = 0; k < totalSteps; k++) {
      var z0 = -d / 2 + k * hp;
      var z1 = z0 + hp;
      var isEven0 = (k % 2 === 0);
      var yt0 = isEven0 ? (-h / 2 + dySheet) : ( h / 2);
      var yb0 = isEven0 ? (-h / 2)           : ( h / 2 - dySheet);
      var yt1 = isEven0 ? ( h / 2)           : (-h / 2 + dySheet);
      var yb1 = isEven0 ? ( h / 2 - dySheet) : (-h / 2);

      var v0 = (k * segLen) / 6.0;
      var v1 = ((k + 1) * segLen) / 6.0;
      var ct0 = isEven0 ? cValley : cPeak;
      var ct1 = isEven0 ? cPeak   : cValley;
      var cb0 = isEven0 ? cPeak   : cValley;
      var cb1 = isEven0 ? cValley : cPeak;
      var ce0 = isEven0 ? cEdgeVl : cEdgePk;
      var ce1 = isEven0 ? cEdgePk : cEdgeVl;

      // Top face (+Y outward normal)
      pushTri([x0, yt0, z0, u0, v0, ct0[0], ct0[1], ct0[2]],
              [x0, yt1, z1, u0, v1, ct1[0], ct1[1], ct1[2]],
              [x1, yt1, z1, u1, v1, ct1[0], ct1[1], ct1[2]]);
      pushTri([x0, yt0, z0, u0, v0, ct0[0], ct0[1], ct0[2]],
              [x1, yt1, z1, u1, v1, ct1[0], ct1[1], ct1[2]],
              [x1, yt0, z0, u1, v0, ct0[0], ct0[1], ct0[2]]);

      // Bottom face (-Y outward normal)
      pushTri([x0, yb0, z0, u0, v0, cb0[0], cb0[1], cb0[2]],
              [x1, yb1, z1, u1, v1, cb1[0], cb1[1], cb1[2]],
              [x0, yb1, z1, u0, v1, cb1[0], cb1[1], cb1[2]]);
      pushTri([x0, yb0, z0, u0, v0, cb0[0], cb0[1], cb0[2]],
              [x1, yb0, z0, u1, v0, cb0[0], cb0[1], cb0[2]],
              [x1, yb1, z1, u1, v1, cb1[0], cb1[1], cb1[2]]);

      // Left cut-edge V-ribbon (-X outward normal — frameless exposed accordion edge!)
      pushTri([x0, yt0, z0, 0, v0, ce0[0], ce0[1], ce0[2]],
              [x0, yb0, z0, 0.08, v0, ce0[0], ce0[1], ce0[2]],
              [x0, yb1, z1, 0.08, v1, ce1[0], ce1[1], ce1[2]]);
      pushTri([x0, yt0, z0, 0, v0, ce0[0], ce0[1], ce0[2]],
              [x0, yb1, z1, 0.08, v1, ce1[0], ce1[1], ce1[2]],
              [x0, yt1, z1, 0, v1, ce1[0], ce1[1], ce1[2]]);

      // Right cut-edge V-ribbon (+X outward normal — frameless exposed accordion edge!)
      pushTri([x1, yt0, z0, 0, v0, ce0[0], ce0[1], ce0[2]],
              [x1, yt1, z1, 0, v1, ce1[0], ce1[1], ce1[2]],
              [x1, yb1, z1, 0.08, v1, ce1[0], ce1[1], ce1[2]]);
      pushTri([x1, yt0, z0, 0, v0, ce0[0], ce0[1], ce0[2]],
              [x1, yb1, z1, 0.08, v1, ce1[0], ce1[1], ce1[2]],
              [x1, yb0, z0, 0.08, v0, ce0[0], ce0[1], ce0[2]]);

      // Back end-cap (-Z) at k=0 and Front end-cap (+Z) at k=totalSteps-1
      if (k === 0) {
        pushTri([x0, yt0, z0, u0, 0, ce0[0], ce0[1], ce0[2]],
                [x1, yt0, z0, u1, 0, ce0[0], ce0[1], ce0[2]],
                [x1, yb0, z0, u1, 0.1, ce0[0], ce0[1], ce0[2]]);
        pushTri([x0, yt0, z0, u0, 0, ce0[0], ce0[1], ce0[2]],
                [x1, yb0, z0, u1, 0.1, ce0[0], ce0[1], ce0[2]],
                [x0, yb0, z0, u0, 0.1, ce0[0], ce0[1], ce0[2]]);
      }
      if (k === totalSteps - 1) {
        pushTri([x0, yt1, z1, u0, 0, ce1[0], ce1[1], ce1[2]],
                [x1, yb1, z1, u1, 0.1, ce1[0], ce1[1], ce1[2]],
                [x1, yt1, z1, u1, 0, ce1[0], ce1[1], ce1[2]]);
        pushTri([x0, yt1, z1, u0, 0, ce1[0], ce1[1], ce1[2]],
                [x0, yb1, z1, u0, 0.1, ce1[0], ce1[1], ce1[2]],
                [x1, yb1, z1, u1, 0.1, ce1[0], ce1[1], ce1[2]]);
      }
    }

    var pleatGeo = new THREE.BufferGeometry();
    pleatGeo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    pleatGeo.setAttribute('uv',       new THREE.Float32BufferAttribute(uvs, 2));
    pleatGeo.setAttribute('color',    new THREE.Float32BufferAttribute(col, 3));
    pleatGeo.computeVertexNormals();

    var tintHex = (item.color && item.color.toLowerCase() !== '#eef2f6' && item.color.toLowerCase() !== '#f2f4f7')
      ? item.color : '#ffffff';
    var pleatMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(tintHex),
      map: getHepaFiberTexture(),
      bumpMap: getHepaFiberBumpTexture(),
      bumpScale: 0.025,
      vertexColors: true,
      roughness: 0.92,
      metalness: 0.0,
      transparent: isTrans,
      opacity: op,
      clippingPlanes: clippingPlanes || []
    });

    var pleatMesh = new THREE.Mesh(pleatGeo, pleatMat);
    pleatMesh.castShadow = !isTrans;
    pleatMesh.receiveShadow = true;
    pleatMesh.userData.pleatCount = pleatCount;
    group.add(pleatMesh);

    // Orthogonal hot-melt glue separator bead lines (top & bottom faces, merged into 1 draw call)
    var beadCount = Math.max(2, Math.min(12, Math.round(w / 4.2)));
    var beadW = Math.min(0.16, Math.max(0.10, w * 0.0044)); // ~1.3 mm at w=30 cm
    var beadH = Math.min(0.065, h * 0.06);
    var beadLen = Math.max(0.4, d - 0.12);
    var bPos = [];
    var bNrm = [];
    function pushBox(cx, cy, cz, sx, sy, sz) {
      var hx = sx / 2, hy = sy / 2, hz = sz / 2;
      var xA = cx - hx, xB = cx + hx, yA = cy - hy, yB = cy + hy, zA = cz - hz, zB = cz + hz;
      var faces = [
        // +Y
        [[xA,yB,zA],[xA,yB,zB],[xB,yB,zB],[xB,yB,zA],[0,1,0]],
        // -Y
        [[xA,yA,zA],[xB,yA,zA],[xB,yA,zB],[xA,yA,zB],[0,-1,0]],
        // -X
        [[xA,yB,zA],[xA,yA,zA],[xA,yA,zB],[xA,yB,zB],[-1,0,0]],
        // +X
        [[xB,yB,zA],[xB,yB,zB],[xB,yA,zB],[xB,yA,zA],[1,0,0]],
        // +Z
        [[xA,yB,zB],[xA,yA,zB],[xB,yA,zB],[xB,yB,zB],[0,0,1]],
        // -Z
        [[xA,yB,zA],[xB,yB,zA],[xB,yA,zA],[xA,yA,zA],[0,0,-1]]
      ];
      faces.forEach(function (fc) {
        var v0 = fc[0], v1 = fc[1], v2 = fc[2], v3 = fc[3], n = fc[4];
        bPos.push(v0[0],v0[1],v0[2], v1[0],v1[1],v1[2], v2[0],v2[1],v2[2],
                  v0[0],v0[1],v0[2], v2[0],v2[1],v2[2], v3[0],v3[1],v3[2]);
        for (var ni = 0; ni < 6; ni++) bNrm.push(n[0], n[1], n[2]);
      });
    }
    var beadStep = w / beadCount;
    for (var bi = 0; bi < beadCount; bi++) {
      var bx = -w / 2 + (bi + 0.5) * beadStep;
      pushBox(bx,  h / 2 - beadH * 0.18, 0, beadW, beadH, beadLen); // top bead line
      pushBox(bx, -h / 2 + beadH * 0.18, 0, beadW, beadH, beadLen); // bottom bead line
    }
    var beadGeo = new THREE.BufferGeometry();
    beadGeo.setAttribute('position', new THREE.Float32BufferAttribute(bPos, 3));
    beadGeo.setAttribute('normal',   new THREE.Float32BufferAttribute(bNrm, 3));
    var beadMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#dce2ea'),
      roughness: 0.45,
      metalness: 0.02,
      transparent: true,
      opacity: isTrans ? op * 0.85 : 0.88,
      clippingPlanes: clippingPlanes || []
    });
    var beadMesh = new THREE.Mesh(beadGeo, beadMat);
    beadMesh.userData.beadCount = beadCount;
    group.add(beadMesh);
  }

  var _hcMeshTex = null;

  function getHcTransducerTex() {
    if (_hcMeshTex) return _hcMeshTex;
    var S = 192;
    var cv = document.createElement('canvas'); cv.width = S; cv.height = S;
    var ctx = cv.getContext('2d');
    ctx.fillStyle = '#aeb8c4'; ctx.fillRect(0, 0, S, S);
    for (var y = 8; y < S; y += 11) {
      for (var x = 8; x < S; x += 11) {
        ctx.beginPath(); ctx.arc(x, y, 3.0, 0, Math.PI * 2);
        ctx.fillStyle = '#1e242c'; ctx.fill();
      }
    }
    ctx.beginPath(); ctx.arc(S / 2, S / 2, S * 0.22, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(20,24,30,0.45)'; ctx.fill();
    _hcMeshTex = makeSharedCanvasTex(cv);
    return _hcMeshTex;
  }

  function buildHCSR04(item, group, clippingPlanes) {
    var w = Math.max(1.5, Number(item.sx) || 4.5);
    var h = Math.max(0.8, Number(item.sy) || 2.0);
    var d = Math.max(0.6, Number(item.sz) || 1.5);
    var W = 4.5, H = 2.0, D = 1.5;
    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    var pcb = boxMesh(W, H, 0.16, '#143A82', { roughness: 0.42 }, clippingPlanes);
    pcb.position.z = -0.52;
    root.add(pcb);

    [[-2.05, -0.80], [2.05, -0.80], [-2.05, 0.80], [2.05, 0.80]].forEach(function (hp) {
      var hr = cylMesh(0.14, 0.14, 0.18, 12, '#cbd5e1', { metalness: 0.78, roughness: 0.25 }, clippingPlanes);
      hr.rotation.x = Math.PI / 2;
      hr.position.set(hp[0], hp[1], -0.52);
      root.add(hr);
    });

    var meshMat = makeStandardMat('#ffffff', { map: getHcTransducerTex(), metalness: 0.65, roughness: 0.3 }, clippingPlanes);
    [-1.28, 1.28].forEach(function (ox) {
      var can = cylMesh(0.80, 0.80, 1.18, 24, '#d2d9e0', { metalness: 0.82, roughness: 0.24 }, clippingPlanes);
      can.rotation.x = Math.PI / 2;
      can.position.set(ox, 0, 0.15);
      root.add(can);
      var face = new THREE.Mesh(new THREE.CircleGeometry(0.70, 24), meshMat);
      face.position.set(ox, 0, 0.745);
      root.add(face);
    });

    var xtal = cylMesh(0.20, 0.20, 0.26, 14, '#d8e0e8', { metalness: 0.86, roughness: 0.22 }, clippingPlanes);
    xtal.scale.set(1.0, 1.0, 2.0);
    xtal.rotation.x = Math.PI / 2;
    xtal.position.set(0, 0.48, -0.34);
    root.add(xtal);

    [-1.1, 0, 1.1].forEach(function (ix) {
      var ic = boxMesh(0.55, 0.85, 0.14, '#1a1e24', { roughness: 0.55 }, clippingPlanes);
      ic.position.set(ix, 0, -0.67);
      root.add(ic);
    });

    var hBase = boxMesh(1.05, 0.25, 0.25, '#1b1f24', { roughness: 0.55 }, clippingPlanes);
    hBase.position.set(0, -0.82, -0.65);
    root.add(hBase);
    [-0.381, -0.127, 0.127, 0.381].forEach(function (px) {
      var pin = boxMesh(0.064, 0.65, 0.064, '#d8e0e8', { metalness: 0.88, roughness: 0.2 }, clippingPlanes);
      pin.position.set(px, -1.10, -0.68);
      root.add(pin);
    });
  }

  var _mq135FrontTex = null;

  var _mq135BackTex  = null;

  var _mq135MeshTex  = null;

  function getMq135FrontTexture() {
    if (_mq135FrontTex) return _mq135FrontTex;
    var CW = 256, CH = 410;
    var W = 2.0, D = 3.2;
    var toX = function (x) { return ((x + W / 2) / W) * CW; };
    var toY = function (z) { return ((z + D / 2) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#113C8A';
    ctx.fillRect(0, 0, CW, CH);

    ctx.strokeStyle = '#1D56BA';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(toX(-0.381), toY(-1.4)); ctx.lineTo(toX(-0.381), toY(-0.98));
    ctx.moveTo(toX(-0.127), toY(-1.4)); ctx.lineTo(toX(-0.127), toY(-0.98));
    ctx.moveTo(toX( 0.127), toY(-1.4)); ctx.lineTo(toX( 0.127), toY(-0.98));
    ctx.moveTo(toX( 0.381), toY(-1.4)); ctx.lineTo(toX( 0.381), toY(-0.98));
    ctx.moveTo(toX( 0.381), toY(-1.12)); ctx.lineTo(toX(0.62), toY(-0.88));
    ctx.stroke();

    // 4 silver mounting rings
    [[-0.76, -1.35], [0.76, -1.35], [-0.76, 1.35], [0.76, 1.35]].forEach(function (h) {
      ctx.beginPath();
      ctx.arc(toX(h[0]), toY(h[1]), toS(0.18), 0, Math.PI * 2);
      ctx.fillStyle = '#d8e0e8';
      ctx.fill();
    });

    // Top 4 solder pads & front labels (AO · DO · GND · VCC)
    var pads = [
      { x: -0.381, t: 'AO'  },
      { x: -0.127, t: 'DO'  },
      { x:  0.127, t: 'GND' },
      { x:  0.381, t: 'VCC' }
    ];
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    pads.forEach(function (p) {
      ctx.beginPath();
      ctx.arc(toX(p.x), toY(-1.38), toS(0.08), 0, Math.PI * 2);
      ctx.fillStyle = '#d8e0e8';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(toX(p.x), toY(-1.38), toS(0.032), 0, Math.PI * 2);
      ctx.fillStyle = '#0d2552';
      ctx.fill();
      ctx.fillStyle = '#f8fafc';
      ctx.font = (p.t.length > 2 ? 'bold 12px' : 'bold 13px') + ' "Segoe UI", Arial, sans-serif';
      ctx.fillText(p.t, toX(p.x), toY(-1.08));
    });

    // Flying-Fish silkscreen
    ctx.fillStyle = '#f8fafc';
    ctx.font = '800 28px "Segoe UI", Arial, sans-serif';
    ctx.fillText('Flying-Fish', toX(-0.04), toY(-0.78));

    // 2 rear trimmer solder pads
    [-0.84, -0.62].forEach(function (pz) {
      ctx.beginPath();
      ctx.arc(toX(0.68), toY(pz), toS(0.06), 0, Math.PI * 2);
      ctx.fillStyle = '#d8e0e8';
      ctx.fill();
    });

    _mq135FrontTex = makeSharedCanvasTex(canvas);
    return _mq135FrontTex;
  }

  function getMq135BackTexture() {
    if (_mq135BackTex) return _mq135BackTex;
    var CW = 256, CH = 410;
    var W = 2.0, D = 3.2;
    // Looking at underside (-Y): +X (VCC) is LEFT, -X (AO) is RIGHT
    var toX = function (x) { return (1 - (x + W / 2) / W) * CW; };
    var toY = function (z) { return ((z + D / 2) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#10377F';
    ctx.fillRect(0, 0, CW, CH);

    ctx.strokeStyle = '#1D56BA';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(toX(0.381), toY(-1.35)); ctx.lineTo(toX(0.381), toY(-0.3));
    ctx.moveTo(toX(0.127), toY(-1.35)); ctx.lineTo(toX(0.127), toY(0.1));
    ctx.moveTo(toX(-0.127), toY(-1.35)); ctx.lineTo(toX(-0.127), toY(-0.4));
    ctx.moveTo(toX(-0.381), toY(-1.35)); ctx.lineTo(toX(-0.381), toY(-0.4));
    ctx.stroke();

    // Rear pin labels: left→right on bottom view = VCC, GND, DO, AO
    // (When rotated 90° CW so pins point RIGHT: top→bottom reads VCC → GND → DO → AO)
    ctx.fillStyle = '#f8fafc';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    [
      { x:  0.381, t: 'VCC' },
      { x:  0.127, t: 'GND' },
      { x: -0.127, t: 'DO'  },
      { x: -0.381, t: 'AO'  }
    ].forEach(function (p) {
      ctx.font = 'bold 13px "Segoe UI", Arial, sans-serif';
      ctx.fillText(p.t, toX(p.x), toY(-1.14));
    });

    // Center MH / MQ Sensor silkscreen
    ctx.font = '800 32px "Segoe UI", Arial, sans-serif';
    ctx.fillText('MH', toX(0), toY(0.14));
    ctx.font = 'bold 18px "Segoe UI", Arial, sans-serif';
    ctx.fillText('MQ Sensor', toX(0), toY(1.06));

    ctx.font = 'bold 11px "Segoe UI", Arial, sans-serif';
    ctx.fillText('POWER_LED', toX(0.45), toY(-0.08));
    ctx.fillText('DOUT_LED', toX(-0.45), toY(-0.08));

    // 4 silver mounting rings
    [[-0.76, -1.35], [0.76, -1.35], [-0.76, 1.35], [0.76, 1.35]].forEach(function (h) {
      ctx.beginPath();
      ctx.arc(toX(h[0]), toY(h[1]), toS(0.18), 0, Math.PI * 2);
      ctx.fillStyle = '#d8e0e8';
      ctx.fill();
    });

    _mq135BackTex = makeSharedCanvasTex(canvas);
    return _mq135BackTex;
  }

  function getMq135MeshTexture() {
    if (_mq135MeshTex) return _mq135MeshTex;
    var S = 256;
    var canvas = document.createElement('canvas');
    canvas.width = S;
    canvas.height = S;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#5c6670';
    ctx.fillRect(0, 0, S, S);
    ctx.strokeStyle = '#d5dce3';
    ctx.lineWidth = 2.6;
    var step = 16;
    for (var i = -S; i < S * 2; i += step) {
      ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i + S, S); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(i + S, 0); ctx.lineTo(i, S); ctx.stroke();
    }
    ctx.strokeStyle = '#2b323a';
    ctx.lineWidth = 1.4;
    for (var j = -S + step / 2; j < S * 2; j += step) {
      ctx.beginPath(); ctx.moveTo(j, 0); ctx.lineTo(j + S, S); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(j + S, 0); ctx.lineTo(j, S); ctx.stroke();
    }
    var tex = makeSharedCanvasTex(canvas);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 2);
    _mq135MeshTex = tex;
    return _mq135MeshTex;
  }

  function buildMQ135(item, group, clippingPlanes) {
    var w = Math.max(0.4, Number(item.sx) || 2.0);
    var h = Math.max(0.4, Number(item.sy) || 2.36);
    var d = Math.max(0.5, Number(item.sz) || 3.2);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var W = 2.0, H = 2.36, D = 3.2;
    var pcbT = 0.16;
    var yBot = -0.68;         // underside clearance for 3362 trimmer (4.8 mm) + bent pins
    var yTop = yBot + pcbT;   // -0.52 (17 mm mesh head rises to +1.18)

    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    // 1. Cobalt navy PCB (20 × 32 × 1.6 mm) with 4 cut-out Ø 3 mm mounting holes
    var hw = W / 2, hd = D / 2;
    var shape = new THREE.Shape();
    shape.moveTo(-hw, -hd);
    shape.lineTo( hw, -hd);
    shape.lineTo( hw,  hd);
    shape.lineTo(-hw,  hd);
    shape.closePath();
    var holePts = [[-0.76, -1.35], [0.76, -1.35], [-0.76, 1.35], [0.76, 1.35]];
    holePts.forEach(function (hp) {
      var p = new THREE.Path();
      p.absarc(hp[0], -hp[1], 0.15, 0, Math.PI * 2, true);
      shape.holes.push(p);
    });

    var pcbGeo = new THREE.ExtrudeGeometry(shape, { depth: pcbT, bevelEnabled: false, curveSegments: 14 });
    pcbGeo.rotateX(-Math.PI / 2);
    var pcbMesh = new THREE.Mesh(pcbGeo, makeStandardMat('#113C8A', mOpts({ roughness: 0.44, metalness: 0.08 }), clippingPlanes));
    pcbMesh.position.y = yBot;
    pcbMesh.castShadow = !isTrans;
    pcbMesh.receiveShadow = true;
    root.add(pcbMesh);

    // Top UV silkscreen cap (+Y)
    var topGeo = new THREE.ShapeGeometry(shape, 14);
    var tPos = topGeo.attributes.position, tUv = topGeo.attributes.uv;
    for (var ti = 0; ti < tPos.count; ti++) {
      tUv.setXY(ti, (tPos.getX(ti) + hw) / W, (tPos.getY(ti) + hd) / D);
    }
    tUv.needsUpdate = true;
    topGeo.rotateX(-Math.PI / 2);
    var topCap = new THREE.Mesh(topGeo, makeStandardMat('#ffffff', mOpts({
      map: getMq135FrontTexture(), roughness: 0.38, metalness: 0.06
    }), clippingPlanes));
    topCap.position.y = yTop + 0.004;
    root.add(topCap);

    // Bottom UV silkscreen cap (-Y, flipped winding)
    var botGeo = new THREE.ShapeGeometry(shape, 14);
    var bPos = botGeo.attributes.position, bUv = botGeo.attributes.uv;
    for (var bi = 0; bi < bPos.count; bi++) {
      bUv.setXY(bi, 1 - (bPos.getX(bi) + hw) / W, (bPos.getY(bi) + hd) / D);
    }
    bUv.needsUpdate = true;
    botGeo.rotateX(-Math.PI / 2);
    if (botGeo.index) {
      var idx = botGeo.index.array;
      for (var ii = 0; ii < idx.length; ii += 3) {
        var tmp = idx[ii + 1]; idx[ii + 1] = idx[ii + 2]; idx[ii + 2] = tmp;
      }
      botGeo.index.needsUpdate = true;
    }
    botGeo.computeVertexNormals();
    var botCap = new THREE.Mesh(botGeo, makeStandardMat('#ffffff', mOpts({
      map: getMq135BackTexture(), roughness: 0.44, metalness: 0.06
    }), clippingPlanes));
    botCap.position.y = yBot - 0.004;
    root.add(botCap);

    var metalMat = makeStandardMat('#d5dce3', mOpts({ metalness: 0.86, roughness: 0.22 }), clippingPlanes);
    var ringMat  = makeStandardMat('#c8d0d8', mOpts({ metalness: 0.80, roughness: 0.26, side: THREE.DoubleSide }), clippingPlanes);
    holePts.forEach(function (hp) {
      var r = new THREE.Mesh(new THREE.CylinderGeometry(0.152, 0.152, pcbT + 0.008, 14, 1, true), ringMat);
      r.position.set(hp[0], yBot + pcbT / 2, hp[1]);
      root.add(r);
    });

    // 2. Front (+Y) cylindrical gas sensor head (Ø 19.5 mm × ~17 mm)
    var headZ = 0.48;
    var bakelite = cylMesh(0.96, 0.96, 0.30, 24, '#24272c', mOpts({ roughness: 0.65 }), clippingPlanes);
    bakelite.position.set(0, yTop + 0.15, headZ);
    root.add(bakelite);

    var flange = cylMesh(0.985, 0.985, 0.16, 24, '#d8e0e8', mOpts({ metalness: 0.85, roughness: 0.22 }), clippingPlanes);
    flange.position.set(0, yTop + 0.38, headZ);
    root.add(flange);

    var meshMat = makeStandardMat('#ffffff', mOpts({ map: getMq135MeshTexture(), metalness: 0.72, roughness: 0.32 }), clippingPlanes);
    var meshCyl = new THREE.Mesh(new THREE.CylinderGeometry(0.82, 0.82, 1.00, 24), meshMat);
    meshCyl.position.set(0, yTop + 0.96, headZ);
    meshCyl.castShadow = !isTrans;
    root.add(meshCyl);

    var domeGeo = new THREE.SphereGeometry(0.82, 24, 12, 0, Math.PI * 2, 0, Math.PI / 2);
    var dome = new THREE.Mesh(domeGeo, meshMat);
    dome.scale.set(1, 0.28, 1);
    dome.position.set(0, yTop + 1.46, headZ);
    root.add(dome);

    var rimTop = new THREE.Mesh(new THREE.TorusGeometry(0.82, 0.045, 8, 24), metalMat);
    rimTop.rotation.x = Math.PI / 2;
    rimTop.position.set(0, yTop + 1.46, headZ);
    root.add(rimTop);

    // 3. Rear (-Y) physically mirror-matched components
    // Blue 3362 square trimmer (7 × 4.8 × 7 mm) on VCC/GND side (+X)
    var vrBody = boxMesh(0.70, 0.48, 0.70, '#1875D1', mOpts({ roughness: 0.42 }), clippingPlanes);
    vrBody.position.set(0.44, yBot - 0.24, -0.58);
    root.add(vrBody);
    var vrRotor = cylMesh(0.21, 0.21, 0.06, 16, '#f1f5f9', mOpts({ roughness: 0.45 }), clippingPlanes);
    vrRotor.position.set(0.44, yBot - 0.50, -0.58);
    root.add(vrRotor);
    var vrS1 = boxMesh(0.26, 0.04, 0.05, '#6c757d', mOpts({ roughness: 0.6 }), clippingPlanes);
    vrS1.position.set(0.44, yBot - 0.53, -0.58);
    root.add(vrS1);
    var vrS2 = boxMesh(0.05, 0.04, 0.26, '#6c757d', mOpts({ roughness: 0.6 }), clippingPlanes);
    vrS2.position.set(0.44, yBot - 0.53, -0.58);
    root.add(vrS2);

    // 8-pin black SOIC LM393 comparator IC on AO/DO side (-X)
    var lm393 = boxMesh(0.40, 0.14, 0.52, '#1c2026', mOpts({ roughness: 0.5 }), clippingPlanes);
    lm393.position.set(-0.46, yBot - 0.07, -0.56);
    root.add(lm393);
    for (var li = 0; li < 4; li++) {
      var lz = -0.56 - 1.5 * 0.127 + li * 0.127;
      [-0.25, 0.25].forEach(function (ox) {
        var leg = boxMesh(0.11, 0.04, 0.045, '#d8e0e8', mOpts({ metalness: 0.86, roughness: 0.22 }), clippingPlanes);
        leg.position.set(-0.46 + ox, yBot - 0.02, lz);
        root.add(leg);
      });
    }

    // 2 SMD LEDs (POWER_LED red, DOUT_LED green) + tiny SMD resistors/caps
    var pwrLed = boxMesh(0.18, 0.08, 0.11, '#ff4d4f', mOpts({ emissive: '#e03131', emissiveIntensity: 0.45 }), clippingPlanes);
    pwrLed.position.set(0.45, yBot - 0.04, 0.08);
    root.add(pwrLed);
    var doutLed = boxMesh(0.18, 0.08, 0.11, '#40c057', mOpts({ emissive: '#2f9e44', emissiveIntensity: 0.4 }), clippingPlanes);
    doutLed.position.set(-0.45, yBot - 0.04, 0.08);
    root.add(doutLed);
    [[-0.22, -0.10], [0.22, -0.10], [-0.45, 0.28], [0.45, 0.28]].forEach(function (pt) {
      var smd = boxMesh(0.14, 0.06, 0.08, '#2b303a', mOpts({ roughness: 0.55 }), clippingPlanes);
      smd.position.set(pt[0], yBot - 0.03, pt[1]);
      root.add(smd);
    });

    // 6 through-hole MQ sensor solder pins (3×2 circular array on rear around headZ)
    for (var pi = 0; pi < 6; pi++) {
      var ang = (pi / 6) * Math.PI * 2;
      var sPin = cylMesh(0.055, 0.035, 0.14, 8, '#d8e0e8', mOpts({ metalness: 0.85, roughness: 0.24 }), clippingPlanes);
      sPin.position.set(Math.cos(ang) * 0.48, yBot - 0.07, headZ + Math.sin(ang) * 0.48);
      root.add(sPin);
    }

    // Top 4-pin 90° right-angle male header on rear edge (-Z protrusion ~9.5 mm)
    var hdrBase = boxMesh(1.02, 0.25, 0.25, '#1b1f24', mOpts({ roughness: 0.56 }), clippingPlanes);
    hdrBase.position.set(0, yBot - 0.13, -1.46);
    root.add(hdrBase);
    [-0.381, -0.127, 0.127, 0.381].forEach(function (hx) {
      var vPin = new THREE.Mesh(new THREE.BoxGeometry(0.064, 0.18, 0.064), metalMat);
      vPin.position.set(hx, yBot - 0.06, -1.38);
      root.add(vPin);
      var hPin = new THREE.Mesh(new THREE.BoxGeometry(0.064, 0.064, 1.06), metalMat);
      hPin.position.set(hx, yBot - 0.13, -2.02);
      root.add(hPin);
    });
  }

  var _sdp810FrontTex  = null;

  var _sdp810BottomTex = null;

  function getSdp810FrontTexture() {
    if (_sdp810FrontTex) return _sdp810FrontTex;
    var CW = 512, CH = 256;
    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#17191E';
    ctx.fillRect(0, 0, CW, CH);
    ctx.strokeStyle = '#2E333D';
    ctx.lineWidth = 5;
    ctx.strokeRect(8, 8, CW - 16, CH - 16);

    ctx.fillStyle = '#9AA3AE';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '800 44px "Segoe UI", Arial, sans-serif';
    ctx.fillText('SENSIRION', CW / 2, 58);
    ctx.font = '700 32px "Segoe UI", Arial, sans-serif';
    ctx.fillText('SDP810 - 125Pa', CW / 2, 118);
    ctx.fillStyle = '#8b949e';
    ctx.font = '600 24px monospace';
    ctx.fillText('PN:1-101597-01', CW / 2, 168);
    ctx.fillText('SN:2604514640',  CW / 2, 206);

    _sdp810FrontTex = makeSharedCanvasTex(canvas);
    return _sdp810FrontTex;
  }

  function getSdp810BottomPcbTexture() {
    if (_sdp810BottomTex) return _sdp810BottomTex;
    var CW = 512, CH = 400;
    var PW = 2.04, PD = 1.64;
    // Matches PlaneGeometry.rotateX(Math.PI/2): +X right (SCL Pin 1), -Z bottom of canvas (rear cutout pins)
    var toX = function (x) { return ((x + PW / 2) / PW) * CW; };
    var toY = function (z) { return ((PD / 2 - z) / PD) * CH; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#185a32';
    ctx.fillRect(0, 0, CW, CH);

    ctx.strokeStyle = '#257d47';
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(toX(-0.30), toY(-0.66)); ctx.lineTo(toX(-0.30), toY(-0.08)); ctx.lineTo(toX(-0.18), toY(0.18));
    ctx.moveTo(toX(-0.10), toY(-0.66)); ctx.lineTo(toX(-0.10), toY(-0.05));
    ctx.moveTo(toX( 0.10), toY(-0.66)); ctx.lineTo(toX( 0.10), toY(-0.05));
    ctx.moveTo(toX( 0.30), toY(-0.66)); ctx.lineTo(toX( 0.30), toY(-0.08)); ctx.lineTo(toX( 0.18), toY(0.18));
    ctx.stroke();

    // 4 pin solder pads (rear edge z = -0.66; Pin 1 = SCL at x = +0.30 is a square silver pad)
    [
      [-0.30, false],
      [-0.10, false],
      [ 0.10, false],
      [ 0.30, true]
    ].forEach(function (pd) {
      var px = toX(pd[0]), py = toY(-0.66);
      ctx.fillStyle = '#d5dce3';
      ctx.strokeStyle = '#8f9aa6';
      ctx.lineWidth = 2.5;
      if (pd[1]) {
        ctx.fillRect(px - 15, py - 15, 30, 30);
        ctx.strokeRect(px - 15, py - 15, 30, 30);
      } else {
        ctx.beginPath(); ctx.arc(px, py, 15, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      }
      ctx.beginPath(); ctx.arc(px, py, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = '#343a40'; ctx.fill();
    });

    // White silkscreen: SENSIRION, vertical 1230319, and "1" directly by SCL Pin 1 (+0.30)
    ctx.fillStyle = '#f8fafc';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '800 32px "Segoe UI", Arial, sans-serif';
    ctx.fillText('SENSIRION', CW / 2, 108);

    ctx.save();
    ctx.translate(CW * 0.20, CH * 0.56);
    ctx.rotate(-Math.PI / 2);
    ctx.font = 'bold 24px monospace';
    ctx.fillText('1230319', 0, 0);
    ctx.restore();

    ctx.font = '800 32px monospace';
    ctx.fillText('1', toX(0.30), toY(-0.41));

    _sdp810BottomTex = makeSharedCanvasTex(canvas);
    return _sdp810BottomTex;
  }

  var _sdpPortTex = {};

  function getSdpPortTexture(high) {
    var key = high ? 'high' : 'low';
    if (_sdpPortTex[key]) return _sdpPortTex[key];
    var canvas = document.createElement('canvas');
    canvas.width = 256;
    canvas.height = 320;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = high ? '#b42318' : '#1d4ed8';
    ctx.fillRect(0, 0, 256, 320);
    ctx.fillStyle = '#ffffff';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '800 76px "Segoe UI", Arial, sans-serif';
    ctx.fillText(high ? 'HIGH' : 'LOW', 128, 62);
    ctx.font = '800 110px "Segoe UI", Arial, sans-serif';
    ctx.fillText(high ? '+' : '\u2212', 128, 152);
    ctx.font = '700 66px "Malgun Gothic", "Segoe UI", sans-serif';
    ctx.fillText(high ? '내부' : '대기', 128, 256);
    _sdpPortTex[key] = makeSharedCanvasTex(canvas);
    return _sdpPortTex[key];
  }

  function addSdpPortLabels(root, clippingPlanes) {
    [[-0.72, true], [0.72, false]].forEach(function (p) {
      var mat = makeStandardMat('#ffffff', { map: getSdpPortTexture(p[1]), roughness: 0.6, metalness: 0.02 }, clippingPlanes);
      var label = new THREE.Mesh(new THREE.PlaneGeometry(0.58, 0.725), mat);
      label.rotation.x = Math.PI;
      label.position.set(p[0], -0.42, -0.906);
      root.add(label);
    });
  }

  function addSdpWireCap(root, yBodyBot, clippingPlanes) {
    var capMat = makeStandardMat('#4aa828', { roughness: 0.5, metalness: 0.02 }, clippingPlanes);
    var plate = new THREE.Mesh(new THREE.BoxGeometry(2.896, 0.35, 1.783), capMat);
    plate.position.set(0, yBodyBot - 0.176, 0);
    plate.castShadow = true;
    root.add(plate);
    [-1, 1].forEach(function (s) {
      var lip = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.488, 1.0), capMat);
      lip.position.set(s * 1.388, yBodyBot + 0.02, 0);
      root.add(lip);
    });
    var housing = new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.42, 0.46), makeStandardMat('#ece7da', { roughness: 0.55 }, clippingPlanes));
    housing.position.set(0, yBodyBot - 0.41, -0.275);
    root.add(housing);
    [[-0.30, '#3b82f6'], [-0.10, '#23272e'], [0.10, '#e03131'], [0.30, '#f2c037']].forEach(function (c) {
      var curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(c[0], yBodyBot - 0.60, -0.275),
        new THREE.Vector3(c[0] * 0.75, yBodyBot - 0.68, -0.275),
        new THREE.Vector3(c[0] * 0.25, yBodyBot - 0.80, -0.275),
        new THREE.Vector3(c[0] * 0.18, yBodyBot - 0.88, -0.275)
      ]);
      var core = new THREE.Mesh(new THREE.TubeGeometry(curve, 12, 0.042, 8, false), makeStandardMat(c[1], { roughness: 0.5 }, clippingPlanes));
      root.add(core);
    });
  }

  function buildSDP810(item, group, clippingPlanes) {
    var w = Math.max(0.5, Number(item.sx) || 2.8);
    var h = Math.max(0.5, Number(item.sy) || 2.4);
    var d = Math.max(0.5, Number(item.sz) || 1.8);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var tubeSpec = item.portSpec === 'sdp81x_v1_1';
    var W = tubeSpec ? 2.9 : 2.8, H = tubeSpec ? 2.705 : 2.4, D = 1.8;
    var scaled = new THREE.Group();
    scaled.scale.set(w / W, h / H, d / D);
    group.add(scaled);
    var root = new THREE.Group();
    root.position.y = tubeSpec ? -0.0925 : 0;
    scaled.add(root);

    var bodyMat = makeStandardMat('#17191E', mOpts({ roughness: 0.42, metalness: 0.08 }), clippingPlanes);
    var rimMat  = makeStandardMat('#2E333D', mOpts({ roughness: 0.36, metalness: 0.12 }), clippingPlanes);
    var frontTexMat = makeStandardMat('#ffffff', mOpts({ map: getSdp810FrontTexture(), roughness: 0.38, metalness: 0.08 }), clippingPlanes);
    var boreMat = makeStandardMat('#07080a', mOpts({ roughness: 0.95, metalness: 0.0 }), clippingPlanes);
    var metalMat = makeStandardMat('#d5dce3', mOpts({ metalness: 0.88, roughness: 0.2 }), clippingPlanes);

    var yBodyBot = -0.93;
    var yBodyTop =  0.095; // 10.25 mm body height
    var bodyH = yBodyTop - yBodyBot;
    var bodyW = 2.20;

    // 1. Hollow-bottom engineering black housing with REAL 8 mm rear-center cutout (x: -0.40..+0.40)
    var topSlab = new THREE.Mesh(new THREE.BoxGeometry(bodyW, 0.22, D), bodyMat);
    topSlab.position.set(0, yBodyTop - 0.11, 0);
    topSlab.castShadow = !isTrans;
    topSlab.receiveShadow = true;
    root.add(topSlab);

    // Front wall (+Z) with SENSIRION laser-engraved texture
    var fWall = new THREE.Mesh(new THREE.BoxGeometry(bodyW, bodyH, 0.16), [bodyMat, bodyMat, bodyMat, bodyMat, frontTexMat, bodyMat]);
    fWall.position.set(0, (yBodyBot + yBodyTop) / 2, D / 2 - 0.08);
    fWall.castShadow = !isTrans;
    fWall.receiveShadow = true;
    root.add(fWall);

    // Left & right side walls (±X)
    [-bodyW / 2 + 0.08, bodyW / 2 - 0.08].forEach(function (sx) {
      var sWall = new THREE.Mesh(new THREE.BoxGeometry(0.16, bodyH, D), bodyMat);
      sWall.position.set(sx, (yBodyBot + yBodyTop) / 2, 0);
      sWall.castShadow = !isTrans;
      sWall.receiveShadow = true;
      root.add(sWall);
    });

    // Split rear wall (-Z): left 0.70 cm + right 0.70 cm + top lintel -> 0.80 cm (8 mm) open center cutout!
    [-0.75, 0.75].forEach(function (rx) {
      var rSide = new THREE.Mesh(new THREE.BoxGeometry(0.70, bodyH, 0.16), bodyMat);
      rSide.position.set(rx, (yBodyBot + yBodyTop) / 2, -D / 2 + 0.08);
      rSide.castShadow = !isTrans;
      rSide.receiveShadow = true;
      root.add(rSide);
    });
    var rLintel = new THREE.Mesh(new THREE.BoxGeometry(0.80, 0.28, 0.16), bodyMat);
    rLintel.position.set(0, yBodyTop - 0.14, -D / 2 + 0.08);
    root.add(rLintel);

    // 2. Left & right +-shaped semicircular mounting ears (total width 28 mm) + side bosses
    function addTubeSpecEar(sideSign) {
      var eShape = new THREE.Shape();
      eShape.moveTo(0, -0.34);
      eShape.lineTo(0.12 * sideSign, -0.34);
      if (sideSign > 0) {
        eShape.absarc(0.12, 0, 0.25, -Math.PI / 2, Math.PI / 2, false);
      } else {
        eShape.absarc(-0.12, 0, 0.25, Math.PI * 1.5, Math.PI * 0.5, true);
      }
      eShape.lineTo(0, 0.34);
      eShape.closePath();
      var hole = new THREE.Path();
      hole.absarc(0.12 * sideSign, 0, 0.145, 0, Math.PI * 2, true);
      eShape.holes.push(hole);
      var eGeo = new THREE.ExtrudeGeometry(eShape, { depth: D, bevelEnabled: false, curveSegments: 20 });
      eGeo.translate(0, 0, -D / 2);
      var ear = new THREE.Mesh(eGeo, rimMat);
      ear.position.set(sideSign * (bodyW / 2 - 0.02), -0.30, 0);
      ear.castShadow = !isTrans;
      root.add(ear);
    }

    function addMountingEar(sideSign) {
      var eShape = new THREE.Shape();
      eShape.moveTo(0, -0.34);
      eShape.lineTo(0.08 * sideSign, -0.34);
      if (sideSign > 0) {
        eShape.absarc(0.08, 0, 0.30, -Math.PI / 2, Math.PI / 2, false);
      } else {
        eShape.absarc(-0.08, 0, 0.30, Math.PI * 1.5, Math.PI * 0.5, true);
      }
      eShape.lineTo(0, 0.34);
      eShape.closePath();
      var hole = new THREE.Path();
      hole.absarc(0.08 * sideSign, 0, 0.155, 0, Math.PI * 2, true);
      eShape.holes.push(hole);

      var eGeo = new THREE.ExtrudeGeometry(eShape, { depth: 0.36, bevelEnabled: false, curveSegments: 16 });
      eGeo.translate(0, 0, -0.18);
      var ear = new THREE.Mesh(eGeo, rimMat);
      ear.position.set(sideSign * (bodyW / 2 - 0.02), -0.30, 0);
      ear.castShadow = !isTrans;
      root.add(ear);

      // Perpendicular horizontal boss forming the "+" side profile
      var boss = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.26, 16), bodyMat);
      boss.rotation.z = Math.PI / 2;
      boss.position.set(sideSign * (bodyW / 2 + 0.04), -0.30, 0.42);
      root.add(boss);
      var bossRear = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.26, 16), bodyMat);
      bossRear.rotation.z = Math.PI / 2;
      bossRear.position.set(sideSign * (bodyW / 2 + 0.04), -0.30, -0.42);
      root.add(bossRear);
    }
    (tubeSpec ? [addTubeSpecEar] : [addMountingEar]).forEach(function (addEar) {
      addEar(-1);
      addEar(1);
    });

    // 3. Top dual barb hose nozzles (LatheGeometry, 10 mm apart, z = +0.18, hollow Ø 2 mm bore)
    var lathePts = [
      new THREE.Vector2(0.10, 0.00),
      new THREE.Vector2(0.21, 0.00),
      new THREE.Vector2(0.21, 0.18),
      new THREE.Vector2(0.30, 0.18),
      new THREE.Vector2(0.30, 0.31),
      new THREE.Vector2(0.17, 0.31),
      new THREE.Vector2(0.17, 0.46),
      new THREE.Vector2(0.24, 0.46),
      new THREE.Vector2(0.16, 0.88),
      new THREE.Vector2(0.16, 1.10),
      new THREE.Vector2(0.10, 1.10),
      new THREE.Vector2(0.10, 0.72)
    ];
    if (tubeSpec) {
      lathePts = [
        [0.10, 0.00], [0.20, 0.00], [0.20, 0.26], [0.40, 0.26], [0.40, 0.385], [0.20, 0.385],
        [0.20, 0.705], [0.26, 0.705], [0.175, 1.12], [0.175, 1.35], [0.10, 1.35], [0.10, 0.97]
      ].map(function (p) { return new THREE.Vector2(p[0], p[1]); });
    }
    var nozzleX = tubeSpec ? 0.63 : 0.50;
    var nozzleY = tubeSpec ? yBodyTop : yBodyTop - 0.01;
    var nozzleZ = tubeSpec ? 0.45 : 0.18;
    var nozzleGeo = new THREE.LatheGeometry(lathePts, 24);
    [-nozzleX, nozzleX].forEach(function (nx) {
      var noz = new THREE.Mesh(nozzleGeo, bodyMat);
      noz.position.set(nx, nozzleY, nozzleZ);
      noz.castShadow = !isTrans;
      noz.receiveShadow = true;
      root.add(noz);
      var borePlug = new THREE.Mesh(new THREE.CylinderGeometry(0.095, 0.095, 0.04, 16), boreMat);
      borePlug.position.set(nx, tubeSpec ? yBodyTop + 1.0 : yBodyTop + 0.74, nozzleZ);
      root.add(borePlug);
    });
    if (tubeSpec) addSdpPortLabels(root, clippingPlanes);

    // 4. Recessed dark green internal PCB facing -Y (SENSIRION, 1230319, 1 = SCL at x = +0.30)
    var pcbGeo = new THREE.PlaneGeometry(2.04, 1.64);
    pcbGeo.rotateX(Math.PI / 2);
    var botPcb = new THREE.Mesh(pcbGeo, makeStandardMat('#ffffff', mOpts({
      map: getSdp810BottomPcbTexture(), roughness: 0.42, metalness: 0.06
    }), clippingPlanes));
    botPcb.position.set(0, -0.76, 0);
    root.add(botPcb);

    // 5. Four silver metal pins (2.0 mm pitch, width 0.5 mm, visible through rear 8 mm cutout)
    // x = -0.30 (SDA) · -0.10 (GND) · +0.10 (VDD) · +0.30 (SCL Pin 1)
    [-0.30, -0.10, 0.10, 0.30].forEach(function (px) {
      var pin = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.48, 0.05), metalMat);
      pin.position.set(px, -0.96, tubeSpec ? -0.275 : -0.66);
      root.add(pin);
    });
    if (item.wireCap) addSdpWireCap(root, yBodyBot, clippingPlanes);

    // 6. Four corner snap-fit fixing legs with outward bottom barb catches
    [[-0.94, -0.64, -1], [0.94, -0.64, 1], [-0.94, 0.64, -1], [0.94, 0.64, 1]].forEach(function (lg) {
      var leg = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.18, 0.16), bodyMat);
      leg.position.set(lg[0], yBodyBot - 0.09, lg[1]);
      root.add(leg);
      var hook = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.06, 0.14), bodyMat);
      hook.position.set(lg[0] + lg[2] * 0.06, yBodyBot - 0.15, lg[1]);
      root.add(hook);
    });
  }

  function buildDHT11(item, group, clippingPlanes) {
    var w = Math.max(1.0, Number(item.sx) || 3.2);
    var h = Math.max(0.6, Number(item.sy) || 1.4);
    var d = Math.max(0.4, Number(item.sz) || 0.8);
    var W = 3.2, H = 1.4, D = 0.8;
    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    var pcb = boxMesh(W, H, 0.16, '#143A82', { roughness: 0.42 }, clippingPlanes);
    pcb.position.z = -0.26;
    root.add(pcb);
    var ring = cylMesh(0.16, 0.16, 0.18, 14, '#cbd5e1', { metalness: 0.75, roughness: 0.28 }, clippingPlanes);
    ring.rotation.x = Math.PI / 2;
    ring.position.set(0.58, 0, -0.26);
    root.add(ring);
    var cage = boxMesh(1.55, 1.20, 0.55, '#2FA4E7', { roughness: 0.38 }, clippingPlanes);
    cage.position.set(-0.68, 0, 0.10);
    root.add(cage);
    for (var r = 0; r < 4; r++) {
      for (var c = 0; c < 4; c++) {
        var slot = boxMesh(0.24, 0.18, 0.04, '#0d4f7a', { roughness: 0.85 }, clippingPlanes);
        slot.position.set(-1.14 + c * 0.31, 0.34 - r * 0.23, 0.37);
        root.add(slot);
      }
    }
    var res = boxMesh(0.26, 0.14, 0.08, '#181c22', { roughness: 0.55 }, clippingPlanes);
    res.position.set(0.95, 0.34, -0.14);
    root.add(res);
    var led = boxMesh(0.22, 0.14, 0.08, '#ef4444', { emissive: '#991b1b', emissiveIntensity: 0.35, roughness: 0.3 }, clippingPlanes);
    led.position.set(0.95, -0.34, -0.14);
    root.add(led);
    var hBase = boxMesh(0.26, 0.78, 0.24, '#1b1f24', { roughness: 0.55 }, clippingPlanes);
    hBase.position.set(1.42, 0, -0.06);
    root.add(hBase);
    [-0.254, 0, 0.254].forEach(function (py) {
      var pin = boxMesh(0.72, 0.064, 0.064, '#d8e0e8', { metalness: 0.88, roughness: 0.2 }, clippingPlanes);
      pin.position.set(1.86, py, -0.06);
      root.add(pin);
    });
  }

  function buildMosfetHW532(item, group, clippingPlanes) {
    var w = Math.max(1.5, Number(item.sx) || 3.4);
    var h = Math.max(0.6, Number(item.sy) || 1.2);
    var d = Math.max(0.8, Number(item.sz) || 1.7);
    var W = 3.4, H = 1.2, D = 1.7;
    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    var yBot = -H / 2, yTop = yBot + 0.16;
    var pcb = boxMesh(W, 0.16, D, '#143A82', { roughness: 0.42 }, clippingPlanes);
    pcb.position.y = yBot + 0.08;
    root.add(pcb);

    [-0.30, 0.48].forEach(function (mx) {
      var tab = boxMesh(0.54, 0.06, 0.26, '#d8e0e8', { metalness: 0.88, roughness: 0.22 }, clippingPlanes);
      tab.position.set(mx, yTop + 0.03, -0.44);
      root.add(tab);
      var pkg = boxMesh(0.64, 0.24, 0.62, '#181c22', { roughness: 0.48 }, clippingPlanes);
      pkg.position.set(mx, yTop + 0.12, -0.04);
      root.add(pkg);
    });
    var opto = boxMesh(0.42, 0.22, 0.48, '#1a1e24', { roughness: 0.5 }, clippingPlanes);
    opto.position.set(-1.02, yTop + 0.11, -0.10);
    root.add(opto);
    var ledR = boxMesh(0.18, 0.08, 0.12, '#ef4444', { emissive: '#991b1b', emissiveIntensity: 0.4 }, clippingPlanes);
    ledR.position.set(-1.12, yTop + 0.04, 0.42);
    root.add(ledR);
    var ledG = boxMesh(0.18, 0.08, 0.12, '#22c55e', { emissive: '#15803d', emissiveIntensity: 0.4 }, clippingPlanes);
    ledG.position.set(-0.82, yTop + 0.04, 0.42);
    root.add(ledG);
    var hb = boxMesh(0.24, 0.24, 0.52, '#1b1f24', { roughness: 0.55 }, clippingPlanes);
    hb.position.set(-1.54, yTop + 0.12, 0);
    root.add(hb);
    [-0.127, 0.127].forEach(function (pz) {
      var pin = boxMesh(0.56, 0.064, 0.064, '#d8e0e8', { metalness: 0.88, roughness: 0.2 }, clippingPlanes);
      pin.position.set(-1.82, yTop + 0.14, pz);
      root.add(pin);
    });
    [-0.42, 0.42].forEach(function (tz) {
      var term = boxMesh(0.76, 0.94, 0.78, '#1F82D6', { roughness: 0.42 }, clippingPlanes);
      term.position.set(1.32, yTop + 0.47, tz);
      root.add(term);
      [-0.18, 0.18].forEach(function (sz) {
        var scr = cylMesh(0.13, 0.13, 0.05, 14, '#d8e0e8', { metalness: 0.88, roughness: 0.2 }, clippingPlanes);
        scr.position.set(1.32, yTop + 0.95, tz + sz);
        root.add(scr);
      });
    });
  }

  var _rc522TopTex = null;

  function getRc522TopTexture() {
    if (_rc522TopTex) return _rc522TopTex;
    var CW = 512, CH = 342;
    var cv = document.createElement('canvas'); cv.width = CW; cv.height = CH;
    var ctx = cv.getContext('2d');
    ctx.fillStyle = '#103B7C'; ctx.fillRect(0, 0, CW, CH);
    ctx.strokeStyle = '#60a5fa'; ctx.lineWidth = 5;
    for (var i = 0; i < 4; i++) {
      var pad = 42 + i * 16;
      ctx.strokeRect(pad, pad, 232 - i * 32, CH - pad * 2);
    }
    ctx.fillStyle = '#ffffff'; ctx.font = 'bold 26px sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('RFID-RC522', 158, 152);
    ctx.fillStyle = '#fef08a'; ctx.fillRect(108, 174, 100, 26);
    ctx.fillStyle = '#7f1d1d'; ctx.font = 'bold 14px sans-serif';
    ctx.fillText('3.3V ONLY', 158, 192);
    _rc522TopTex = makeSharedCanvasTex(cv);
    return _rc522TopTex;
  }

  function buildRC522(item, group, clippingPlanes) {
    var w = Math.max(2, Number(item.sx) || 6.0);
    var h = Math.max(1.5, Number(item.sy) || 4.0);
    var d = Math.max(0.25, Number(item.sz) || 0.5);
    var W = 6.0, H = 4.0, D = 0.5;
    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    var pcb = new THREE.Mesh(
      new THREE.BoxGeometry(W, H, 0.16),
      [
        makeStandardMat('#0c2a61', { roughness: 0.45 }, clippingPlanes),
        makeStandardMat('#0c2a61', { roughness: 0.45 }, clippingPlanes),
        makeStandardMat('#0c2a61', { roughness: 0.45 }, clippingPlanes),
        makeStandardMat('#0c2a61', { roughness: 0.45 }, clippingPlanes),
        makeStandardMat('#ffffff', { map: getRc522TopTexture(), roughness: 0.36 }, clippingPlanes),
        makeStandardMat('#0b2252', { roughness: 0.5 }, clippingPlanes)
      ]
    );
    pcb.position.z = -0.10;
    root.add(pcb);
    var ic = boxMesh(0.75, 0.75, 0.10, '#181c22', { roughness: 0.48 }, clippingPlanes);
    ic.position.set(1.60, 0.10, 0.03);
    root.add(ic);
    var xtal = boxMesh(0.95, 0.38, 0.18, '#d8e0e8', { metalness: 0.86, roughness: 0.22 }, clippingPlanes);
    xtal.position.set(1.60, 1.05, 0.07);
    root.add(xtal);
    var led = boxMesh(0.24, 0.14, 0.08, '#ef4444', { emissive: '#991b1b', emissiveIntensity: 0.45 }, clippingPlanes);
    led.position.set(2.35, -0.75, 0.02);
    root.add(led);
    var hb = boxMesh(2.05, 0.24, 0.24, '#1b1f24', { roughness: 0.55 }, clippingPlanes);
    hb.position.set(0, -1.78, 0.10);
    root.add(hb);
    for (var i = 0; i < 8; i++) {
      var pin = boxMesh(0.064, 0.064, 0.52, '#d8e0e8', { metalness: 0.88, roughness: 0.2 }, clippingPlanes);
      pin.position.set(-0.889 + i * 0.254, -1.78, 0.28);
      root.add(pin);
    }
  }

  function buildOV5647(item, group, clippingPlanes) {
    var w = item.sx, h = item.sy, d = item.sz;
    var pcb = boxMesh(w, h, d * 0.32, '#2f9e44', { roughness: 0.45 }, clippingPlanes);
    pcb.position.z = -d * 0.3;
    group.add(pcb);
    var base = boxMesh(w * 0.48, h * 0.48, d * 0.48, '#212529', { roughness: 0.4 }, clippingPlanes);
    base.position.z = d * 0.05;
    group.add(base);
    var lens = cylMesh(w * 0.2, w * 0.2, d * 0.4, 16, '#868e96', { metalness: 0.75, roughness: 0.2 }, clippingPlanes);
    lens.rotation.x = Math.PI / 2;
    lens.position.z = d * 0.32;
    group.add(lens);
  }

  var _sg90Tex = null;

  function getSg90LabelTex() {
    if (_sg90Tex) return _sg90Tex;
    var cv = document.createElement('canvas'); cv.width = 256; cv.height = 128;
    var ctx = cv.getContext('2d');
    ctx.fillStyle = '#1C7CD6'; ctx.fillRect(0, 0, 256, 128);
    ctx.strokeStyle = '#93c5fd'; ctx.lineWidth = 4; ctx.strokeRect(10, 10, 236, 108);
    ctx.fillStyle = '#ffffff'; ctx.font = 'bold 34px sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('TowerPro', 128, 52);
    ctx.fillStyle = '#e0f2fe'; ctx.font = 'bold 26px sans-serif';
    ctx.fillText('Micro Servo 9g', 128, 86);
    ctx.fillStyle = '#fde68a'; ctx.font = 'bold 24px sans-serif';
    ctx.fillText('SG90', 128, 114);
    _sg90Tex = makeSharedCanvasTex(cv);
    return _sg90Tex;
  }

  function buildServo(item, group, clippingPlanes) {
    var w = item.sx || 2.3, h = item.sy || 2.9, d = item.sz || 1.2;
    var body = boxMesh(w, h * 0.76, d, '#1C7CD6', { transparent: true, opacity: 0.85, roughness: 0.35 }, clippingPlanes);
    body.position.y = -h * 0.08;
    group.add(body);
    var g1 = cylMesh(d * 0.28, d * 0.28, d * 0.32, 12, '#f8fafc', { roughness: 0.5 }, clippingPlanes);
    g1.position.set(w * 0.14, h * 0.14, 0);
    group.add(g1);
    var g2 = cylMesh(d * 0.20, d * 0.20, d * 0.26, 10, '#e2e8f0', { roughness: 0.5 }, clippingPlanes);
    g2.position.set(-w * 0.12, h * 0.08, 0);
    group.add(g2);
    var lbl = new THREE.Mesh(
      new THREE.PlaneGeometry(w * 0.86, h * 0.36),
      makeStandardMat('#ffffff', { map: getSg90LabelTex(), roughness: 0.4 }, clippingPlanes)
    );
    lbl.position.set(0, -h * 0.10, d / 2 + 0.01);
    group.add(lbl);
    var ear = boxMesh(w * 1.40, h * 0.09, d, '#1864ab', { transparent: true, opacity: 0.88, roughness: 0.4 }, clippingPlanes);
    ear.position.y = h * 0.16;
    group.add(ear);
    var gear = cylMesh(d * 0.44, d * 0.44, h * 0.20, 18, '#1864ab', { roughness: 0.38 }, clippingPlanes);
    gear.position.set(w * 0.22, h * 0.38, 0);
    group.add(gear);
    var horn = boxMesh(w * 0.74, h * 0.08, d * 0.26, '#f8fafc', { roughness: 0.48 }, clippingPlanes);
    horn.position.set(w * 0.46, h * 0.47, 0);
    group.add(horn);
    var scr = cylMesh(d * 0.10, d * 0.10, h * 0.10, 10, '#cbd5e1', { metalness: 0.85, roughness: 0.2 }, clippingPlanes);
    scr.position.set(w * 0.22, h * 0.49, 0);
    group.add(scr);
    [['#f97316', -0.09], ['#dc2626', 0], ['#78350f', 0.09]].forEach(function (wc) {
      var wr = boxMesh(0.42, 0.09, 0.08, wc[0], { roughness: 0.5 }, clippingPlanes);
      wr.position.set(-w / 2 - 0.18, -h * 0.32, wc[1]);
      group.add(wr);
    });
  }

  var _unoCapTopTex = null;

  function makeSharedCanvasTex(canvas) {
    var tex = new THREE.CanvasTexture(canvas);
    tex.anisotropy = 4;
    tex.needsUpdate = true;
    tex.userData = { shared: true };
    return tex;
  }

  function getUnoCapTopTexture() {
    if (_unoCapTopTex) return _unoCapTopTex;
    var S = 128;
    var canvas = document.createElement('canvas');
    canvas.width = S;
    canvas.height = S;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#d6dde5';
    ctx.fillRect(0, 0, S, S);
    // Polarity dark crescent on left side
    ctx.save();
    ctx.beginPath();
    ctx.arc(S / 2, S / 2, S * 0.48, 0, Math.PI * 2);
    ctx.clip();
    ctx.fillStyle = '#212529';
    ctx.fillRect(0, 0, S * 0.24, S);
    ctx.restore();
    // Rating text
    ctx.fillStyle = '#1f2937';
    ctx.font = 'bold 26px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('47', S * 0.56, S * 0.30);
    ctx.font = 'bold 22px sans-serif';
    ctx.fillText('25V', S * 0.56, S * 0.55);
    ctx.fillText('VT', S * 0.56, S * 0.78);
    _unoCapTopTex = makeSharedCanvasTex(canvas);
    return _unoCapTopTex;
  }

  var _megaTopTex = null;

  var _megaBotTex = null;

  var _megaMcuTex = null;

  function getMegaMcuTopTexture() {
    if (_megaMcuTex) return _megaMcuTex;
    var S = 256;
    var canvas = document.createElement('canvas');
    canvas.width = S;
    canvas.height = S;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#1e2228';
    ctx.fillRect(0, 0, S, S);
    ctx.fillStyle = '#6c757d';
    ctx.beginPath(); ctx.arc(36, 36, 10, 0, Math.PI * 2); ctx.fill();
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#9aa4ae';
    ctx.font = 'bold 28px "Segoe UI", Arial, sans-serif';
    ctx.fillText('ATMEL', S / 2, S * 0.34);
    ctx.fillStyle = '#c5ced6';
    ctx.font = 'bold 27px monospace';
    ctx.fillText('ATMEGA2560', S / 2, S * 0.52);
    ctx.fillStyle = '#8f9aa6';
    ctx.font = 'bold 22px monospace';
    ctx.fillText('16U-TH', S / 2, S * 0.69);
    _megaMcuTex = makeSharedCanvasTex(canvas);
    return _megaMcuTex;
  }

  function getMegaTopTexture() {
    if (_megaTopTex) return _megaTopTex;
    var CW = 1024, CH = 538;
    var W = 10.15, D = 5.33;
    var toX = function (x) { return ((x + W / 2) / W) * CW; };
    var toY = function (z) { return ((z + D / 2) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#0d4c92';
    ctx.fillRect(0, 0, CW, CH);

    // Subtle multi-trace copper bus lines
    ctx.strokeStyle = '#1b6bc4';
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.moveTo(toX(-1.1), toY(-2.1)); ctx.lineTo(toX(-1.1), toY(-1.0)); ctx.lineTo(toX(-0.5), toY(-0.6));
    ctx.moveTo(toX(-0.4), toY(-2.1)); ctx.lineTo(toX(-0.4), toY(-1.2)); ctx.lineTo(toX(0.3), toY(-1.2));
    ctx.moveTo(toX(0.8), toY(-0.5)); ctx.lineTo(toX(3.8), toY(-0.5));
    ctx.moveTo(toX(0.8), toY(-0.3)); ctx.lineTo(toX(3.8), toY(-0.3));
    ctx.moveTo(toX(0.8), toY(0.5)); ctx.lineTo(toX(3.8), toY(0.5));
    ctx.moveTo(toX(0.8), toY(0.7)); ctx.lineTo(toX(3.8), toY(0.7));
    ctx.moveTo(toX(-1.6), toY(0.4)); ctx.lineTo(toX(-0.7), toY(0.4)); ctx.lineTo(toX(-0.7), toY(1.9));
    ctx.moveTo(toX(0.4), toY(0.8)); ctx.lineTo(toX(0.4), toY(1.8)); ctx.lineTo(toX(2.9), toY(1.8));
    ctx.stroke();

    // 4 gold-rimmed mounting hole rings
    [[-3.96, -2.32], [-3.26, 2.32], [3.74, -2.30], [3.77, 2.30]].forEach(function (h) {
      ctx.beginPath(); ctx.arc(toX(h[0]), toY(h[1]), toS(0.19), 0, Math.PI * 2);
      ctx.fillStyle = '#d8e0e8'; ctx.fill();
      ctx.strokeStyle = '#b99c4a'; ctx.lineWidth = 4; ctx.stroke();
    });

    // Top-left MADE IN CHINA
    ctx.fillStyle = '#f1f5f9';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 13px "Segoe UI", Arial, sans-serif';
    ctx.fillText('MADE IN', toX(-4.62), toY(-2.43));
    ctx.fillText('CHINA',   toX(-4.62), toY(-2.25));

    // X1 4-pad white silkscreen box
    ctx.strokeStyle = '#f1f5f9';
    ctx.lineWidth = 2;
    ctx.strokeRect(toX(-3.06), toY(0.13), toS(0.82), toS(0.26));
    ctx.fillStyle = '#d8e0e8';
    ctx.fillRect(toX(-2.98), toY(0.19), toS(0.13), toS(0.13));
    [-2.73, -2.55, -2.37].forEach(function (px) {
      ctx.beginPath(); ctx.arc(toX(px), toY(0.26), toS(0.065), 0, Math.PI * 2); ctx.fill();
    });
    ctx.save();
    ctx.translate(toX(-3.18), toY(0.26));
    ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = '#f1f5f9';
    ctx.font = 'bold 13px monospace';
    ctx.fillText('X1', 0, 0);
    ctx.restore();

    // LED labels
    ctx.textAlign = 'left';
    ctx.font = 'bold 12px "Segoe UI", Arial, sans-serif';
    ctx.fillText('TX', toX(-1.50), toY(-0.88));
    ctx.fillText('RX', toX(-1.50), toY(-0.47));
    ctx.fillText('L',  toX(-1.50), toY(0.24));
    ctx.fillText('ON', toX(-1.50), toY(0.65));

    // ICSP & RESET labels
    ctx.textAlign = 'center';
    ctx.font = 'bold 14px monospace';
    ctx.fillText('ICSP', toX(1.52), toY(-0.46));
    ctx.fillText('1', toX(1.16), toY(-0.19));
    ctx.save();
    ctx.translate(toX(2.06), toY(0.06));
    ctx.rotate(-Math.PI / 2);
    ctx.font = 'bold 13px "Segoe UI", Arial, sans-serif';
    ctx.fillText('RESET', 0, 0);
    ctx.restore();

    // Main title MEGA 2560
    ctx.fillStyle = '#ffffff';
    ctx.font = '800 30px "Segoe UI", Arial, sans-serif';
    ctx.fillText('MEGA 2560', toX(2.38), toY(1.00));

    // Vertical pin labels helper
    function drawVertLabels(labels, xc, zStart, align) {
      var p = 0.254;
      labels.forEach(function (t, i) {
        if (!t) return;
        var lx = xc - ((labels.length - 1) * p) / 2 + i * p;
        ctx.save();
        ctx.translate(toX(lx), toY(zStart));
        ctx.rotate(-Math.PI / 2);
        ctx.textAlign = align;
        ctx.fillStyle = '#f1f5f9';
        ctx.font = 'bold ' + (t.length >= 5 ? 12 : 14) + 'px monospace';
        ctx.fillText(t, 0, 0);
        ctx.restore();
      });
    }

    drawVertLabels(['SCL','SDA','AREF','GND','13','12','11','10','9','8'], -2.26, -2.17, 'right');
    drawVertLabels(['7','6','5','4','3','2','TX0→1','RX0←0'], 0.16, -2.17, 'right');
    drawVertLabels(['TX3 14','RX3 15','TX2 16','RX2 17','TX1 18','RX1 19','SDA 20','SCL 21'], 2.36, -2.17, 'right');

    ctx.strokeStyle = '#f1f5f9';
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(toX(-1.24), toY(-1.55)); ctx.lineTo(toX(0.68), toY(-1.55));
    ctx.moveTo(toX(1.36), toY(-1.52));  ctx.lineTo(toX(3.36), toY(-1.52));
    ctx.stroke();
    ctx.textAlign = 'center';
    ctx.font = 'bold 14px "Segoe UI", Arial, sans-serif';
    ctx.fillText('PWM', toX(-0.28), toY(-1.40));
    ctx.font = 'bold 12px "Segoe UI", Arial, sans-serif';
    ctx.fillText('COMMUNICATION', toX(2.36), toY(-1.37));

    drawVertLabels(['','5V','RESET','3.3V','5V','GND','GND','VIN'], -1.84, 2.15, 'left');
    drawVertLabels(['A0','A1','A2','A3','A4','A5','A6','A7'], 0.32, 2.15, 'left');
    drawVertLabels(['A8','A9','A10','A11','A12','A13','A14','A15'], 2.46, 2.15, 'left');

    ctx.beginPath();
    ctx.moveTo(toX(-2.58), toY(1.59)); ctx.lineTo(toX(-0.84), toY(1.59));
    ctx.moveTo(toX(-0.68), toY(1.74)); ctx.lineTo(toX(3.46), toY(1.74));
    ctx.stroke();
    ctx.font = 'bold 14px "Segoe UI", Arial, sans-serif';
    ctx.fillText('POWER', toX(-1.71), toY(1.44));
    ctx.fillText('ANALOG IN', toX(1.39), toY(1.58));

    // Right 2×18 DIGITAL labels
    ctx.save();
    ctx.translate(toX(3.68), toY(0));
    ctx.rotate(-Math.PI / 2);
    ctx.font = '800 17px "Segoe UI", Arial, sans-serif';
    ctx.fillText('DIGITAL', 0, 0);
    ctx.restore();
    ctx.font = 'bold 13px monospace';
    ctx.fillText('5V', toX(4.34), toY(-2.49));
    ctx.fillText('GND', toX(4.34), toY(2.49));
    for (var lr = 1; lr <= 16; lr++) {
      var lz = -8.5 * 0.254 + lr * 0.254;
      ctx.font = 'bold 12px monospace';
      ctx.textAlign = 'right';
      ctx.fillText(String(20 + lr * 2), toX(4.01), toY(lz));
      ctx.textAlign = 'left';
      ctx.fillText(String(21 + lr * 2), toX(4.65), toY(lz));
    }

    _megaTopTex = makeSharedCanvasTex(canvas);
    return _megaTopTex;
  }

  function getMegaBottomTexture() {
    if (_megaBotTex) return _megaBotTex;
    var CW = 1024, CH = 538;
    var W = 10.15, D = 5.33;
    // Flip top-to-bottom (matching BH1750/RGB LED/HC-06) so RX=180° rear view is right-side up
    var toX = function (x) { return ((x + W / 2) / W) * CW; };
    var toY = function (z) { return ((D / 2 - z) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#0b3e79';
    ctx.fillRect(0, 0, CW, CH);

    ctx.strokeStyle = '#185ba8';
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(toX(-3.0), toY(-1.8)); ctx.lineTo(toX(3.5), toY(-1.8));
    ctx.moveTo(toX(-2.2), toY(1.6));  ctx.lineTo(toX(3.5), toY(1.6));
    ctx.moveTo(toX(0.0), toY(-1.8));  ctx.lineTo(toX(0.0), toY(1.6));
    ctx.moveTo(toX(2.4), toY(-1.8));  ctx.lineTo(toX(2.4), toY(1.6));
    ctx.stroke();

    // Mounting hole rings on rear
    [[-3.96, -2.32], [-3.26, 2.32], [3.74, -2.30], [3.77, 2.30]].forEach(function (h) {
      ctx.beginPath(); ctx.arc(toX(h[0]), toY(h[1]), toS(0.19), 0, Math.PI * 2);
      ctx.fillStyle = '#c8d0d8'; ctx.fill();
      ctx.strokeStyle = '#b99c4a'; ctx.lineWidth = 3.5; ctx.stroke();
    });

    function drawPad(px, pz) {
      ctx.beginPath(); ctx.arc(toX(px), toY(pz), toS(0.078), 0, Math.PI * 2);
      ctx.fillStyle = '#d4dce4'; ctx.fill();
      ctx.beginPath(); ctx.arc(toX(px), toY(pz), toS(0.032), 0, Math.PI * 2);
      ctx.fillStyle = '#343a40'; ctx.fill();
    }
    function drawPadRow(count, xc, zc) {
      for (var i = 0; i < count; i++) drawPad(xc - ((count - 1) * 0.254) / 2 + i * 0.254, zc);
    }
    drawPadRow(10, -2.26, -2.38); drawPadRow(8, 0.16, -2.38); drawPadRow(8, 2.36, -2.38);
    drawPadRow(8, -1.84, 2.38);   drawPadRow(8, 0.32, 2.38);  drawPadRow(8, 2.46, 2.38);
    for (var r = 0; r < 18; r++) {
      var rz = -8.5 * 0.254 + r * 0.254;
      drawPad(4.213, rz); drawPad(4.467, rz);
    }
    // ICSP 6 pads & X1 4 pads
    for (var ix = 0; ix < 2; ix++) for (var iz = 0; iz < 3; iz++) drawPad(1.52 + (ix - 0.5) * 0.254, 0.06 + (iz - 1) * 0.254);
    [-2.92, -2.74, -2.56, -2.38].forEach(function (px) { drawPad(px, 0.26); });

    // USB-B & DC jack mounting solder tabs
    ctx.fillStyle = '#cfd6de';
    [[-4.9, -1.7], [-4.9, -0.7], [-4.3, -1.7], [-4.3, -0.7]].forEach(function (t) {
      ctx.fillRect(toX(t[0]) - 8, toY(t[1]) - 8, 16, 16);
    });
    [[-5.0, 1.87], [-4.3, 1.87], [-4.3, 1.50]].forEach(function (t) {
      ctx.fillRect(toX(t[0]) - 7, toY(t[1]) - 11, 14, 22);
    });

    ctx.fillStyle = '#e7f5ff';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 24px "Segoe UI", Arial, sans-serif';
    ctx.fillText('MEGA 2560 R3 (CH340G)', toX(-0.55), toY(-1.05));

    _megaBotTex = makeSharedCanvasTex(canvas);
    return _megaBotTex;
  }

  function buildArduinoMega(item, group, clippingPlanes) {
    var w = Math.max(2, Number(item.sx) || 10.15);
    var h = Math.max(0.5, Number(item.sy) || 1.26);
    var d = Math.max(2, Number(item.sz) || 5.33);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var W = 10.15, D = 5.33, H = 1.26, pcbT = 0.16, hdrH = 0.80;
    var yBot = -H / 2;       // -0.63
    var yTop = yBot + pcbT;  // -0.47 (female headers reach yTop + 0.80 = +0.33; USB-B/DC reach yTop + 1.10 = +0.63)

    var megaRoot = new THREE.Group();
    megaRoot.scale.set(w / W, h / H, d / D);
    group.add(megaRoot);

    // 1. Stepped-notch PCB (101.5 × 53.3 × 1.6 mm) + 6 mounting holes
    var shape = new THREE.Shape();
    shape.moveTo(-5.075, -2.665);
    shape.lineTo( 4.825, -2.665);
    shape.lineTo( 4.825, -2.35);
    shape.lineTo( 5.075, -2.10);
    shape.lineTo( 5.075,  0.85);
    shape.lineTo( 4.825,  1.10);
    shape.lineTo( 4.825,  2.665);
    shape.lineTo(-5.075,  2.665);
    shape.closePath();

    var goldHoles = [[-3.96, -2.32], [-3.26, 2.32], [3.74, -2.30], [3.77, 2.30]];
    var plainHoles = [[1.50, -1.04], [1.08, 1.14]];
    goldHoles.concat(plainHoles).forEach(function (hp) {
      var p = new THREE.Path();
      p.absarc(hp[0], -hp[1], 0.155, 0, Math.PI * 2, true);
      shape.holes.push(p);
    });

    var pcbGeo = new THREE.ExtrudeGeometry(shape, { depth: pcbT, bevelEnabled: false, curveSegments: 16 });
    pcbGeo.rotateX(-Math.PI / 2);
    var pcbMesh = new THREE.Mesh(pcbGeo, makeStandardMat('#0b4482', mOpts({ roughness: 0.42, metalness: 0.1 }), clippingPlanes));
    pcbMesh.position.y = yBot;
    pcbMesh.castShadow = !isTrans;
    pcbMesh.receiveShadow = true;
    megaRoot.add(pcbMesh);

    var topGeo = new THREE.ShapeGeometry(shape, 16);
    var tPos = topGeo.attributes.position, tUv = topGeo.attributes.uv;
    for (var i = 0; i < tPos.count; i++) tUv.setXY(i, (tPos.getX(i) + W / 2) / W, (tPos.getY(i) + D / 2) / D);
    tUv.needsUpdate = true;
    topGeo.rotateX(-Math.PI / 2);
    var topCap = new THREE.Mesh(topGeo, makeStandardMat('#ffffff', mOpts({ map: getMegaTopTexture(), roughness: 0.36, metalness: 0.08 }), clippingPlanes));
    topCap.position.y = yTop + 0.004;
    megaRoot.add(topCap);

    var botGeo = new THREE.ShapeGeometry(shape, 16);
    var bPos = botGeo.attributes.position, bUv = botGeo.attributes.uv;
    for (var bi = 0; bi < bPos.count; bi++) bUv.setXY(bi, (bPos.getX(bi) + W / 2) / W, (D / 2 - bPos.getY(bi)) / D);
    bUv.needsUpdate = true;
    botGeo.rotateX(-Math.PI / 2);
    if (botGeo.index) {
      var idx = botGeo.index.array;
      for (var ii = 0; ii < idx.length; ii += 3) { var tmp = idx[ii + 1]; idx[ii + 1] = idx[ii + 2]; idx[ii + 2] = tmp; }
      botGeo.index.needsUpdate = true;
    }
    botGeo.computeVertexNormals();
    var botCap = new THREE.Mesh(botGeo, makeStandardMat('#ffffff', mOpts({ map: getMegaBottomTexture(), roughness: 0.45, metalness: 0.05 }), clippingPlanes));
    botCap.position.y = yBot - 0.004;
    megaRoot.add(botCap);

    var goldRingMat = makeStandardMat('#b99c4a', mOpts({ metalness: 0.78, roughness: 0.28, side: THREE.DoubleSide }), clippingPlanes);
    goldHoles.forEach(function (hp) {
      var r = new THREE.Mesh(new THREE.CylinderGeometry(0.158, 0.158, pcbT + 0.008, 16, 1, true), goldRingMat);
      r.position.set(hp[0], yBot + pcbT / 2, hp[1]);
      megaRoot.add(r);
    });

    // 2. USB-B silver connector & DC barrel jack (protruding left, height ~11 mm)
    var usbBody = boxMesh(1.60, 1.10, 1.20, '#d6dce2', mOpts({ metalness: 0.85, roughness: 0.22 }), clippingPlanes);
    usbBody.position.set(-4.85, yTop + 0.55, -1.18);
    megaRoot.add(usbBody);
    var usbCav = boxMesh(0.08, 0.82, 0.86, '#15181c', mOpts({ roughness: 0.85 }), clippingPlanes);
    usbCav.position.set(-5.62, yTop + 0.55, -1.18);
    megaRoot.add(usbCav);
    var usbTongue = boxMesh(0.12, 0.30, 0.42, '#e9ecef', mOpts({ roughness: 0.5 }), clippingPlanes);
    usbTongue.position.set(-5.60, yTop + 0.55, -1.18);
    megaRoot.add(usbTongue);

    var dcBody = boxMesh(1.42, 1.08, 0.90, '#1b1f24', mOpts({ roughness: 0.62 }), clippingPlanes);
    dcBody.position.set(-4.74, yTop + 0.54, 1.87);
    megaRoot.add(dcBody);
    var dcBore = cylMesh(0.28, 0.28, 0.14, 16, '#090b0d', mOpts({ roughness: 0.9 }), clippingPlanes);
    dcBore.rotation.z = Math.PI / 2;
    dcBore.position.set(-5.42, yTop + 0.54, 1.87);
    megaRoot.add(dcBore);
    var dcPin = cylMesh(0.085, 0.085, 0.22, 12, '#cfd6de', mOpts({ metalness: 0.86, roughness: 0.22 }), clippingPlanes);
    dcPin.rotation.z = Math.PI / 2;
    dcPin.position.set(-5.37, yTop + 0.54, 1.87);
    megaRoot.add(dcPin);

    // 3. Seven beveled female pin headers (EXACT 8.0 mm height above yTop)
    function addFemaleHeaderGrid(colsX, rowsZ, xCenter, zCenter) {
      var pitch = 0.254;
      var lenX = colsX * pitch, lenZ = rowsZ * pitch;
      var hX = lenX / 2, hZ = lenZ / 2;
      var ho = 0.104, hi = 0.048, bevH = 0.068, cavD = 0.24;
      var yBev = hdrH - bevH, yBotH = hdrH - cavD;
      var gH = [], gB = [], gD = [];
      function pq(arr, p0, p1, p2, p3) {
        arr.push(p0[0],p0[1],p0[2], p1[0],p1[1],p1[2], p2[0],p2[1],p2[2], p0[0],p0[1],p0[2], p2[0],p2[1],p2[2], p3[0],p3[1],p3[2]);
      }
      pq(gH, [-hX,hdrH,hZ], [-hX,0,hZ], [hX,0,hZ], [hX,hdrH,hZ]);
      pq(gH, [hX,hdrH,-hZ], [hX,0,-hZ], [-hX,0,-hZ], [-hX,hdrH,-hZ]);
      pq(gH, [-hX,hdrH,-hZ], [-hX,0,-hZ], [-hX,0,hZ], [-hX,hdrH,hZ]);
      pq(gH, [hX,hdrH,hZ], [hX,0,hZ], [hX,0,-hZ], [hX,hdrH,-hZ]);
      pq(gH, [-hX,0,-hZ], [hX,0,-hZ], [hX,0,hZ], [-hX,0,hZ]);
      for (var ix = 0; ix < colsX; ix++) {
        for (var iz = 0; iz < rowsZ; iz++) {
          var px = -((colsX - 1) * pitch) / 2 + ix * pitch;
          var pz = -((rowsZ - 1) * pitch) / 2 + iz * pitch;
          var x0 = px - pitch / 2, x1 = px + pitch / 2;
          var z0 = pz - pitch / 2, z1 = pz + pitch / 2;
          pq(gH, [x0,hdrH,z0], [x0,hdrH,pz-ho], [x1,hdrH,pz-ho], [x1,hdrH,z0]);
          pq(gH, [x0,hdrH,pz+ho], [x0,hdrH,z1], [x1,hdrH,z1], [x1,hdrH,pz+ho]);
          pq(gH, [x0,hdrH,pz-ho], [x0,hdrH,pz+ho], [px-ho,hdrH,pz+ho], [px-ho,hdrH,pz-ho]);
          pq(gH, [px+ho,hdrH,pz-ho], [px+ho,hdrH,pz+ho], [x1,hdrH,pz+ho], [x1,hdrH,pz-ho]);
          pq(gB, [px-ho,hdrH,pz-ho], [px-hi,yBev,pz-hi], [px+hi,yBev,pz-hi], [px+ho,hdrH,pz-ho]);
          pq(gB, [px+ho,hdrH,pz+ho], [px+hi,yBev,pz+hi], [px-hi,yBev,pz+hi], [px-ho,hdrH,pz+ho]);
          pq(gB, [px-ho,hdrH,pz+ho], [px-hi,yBev,pz+hi], [px-hi,yBev,pz-hi], [px-ho,hdrH,pz-ho]);
          pq(gB, [px+ho,hdrH,pz-ho], [px+hi,yBev,pz-hi], [px+hi,yBev,pz+hi], [px+ho,hdrH,pz+ho]);
          pq(gD, [px-hi,yBev,pz-hi], [px-hi,yBotH,pz-hi], [px+hi,yBotH,pz-hi], [px+hi,yBev,pz-hi]);
          pq(gD, [px+hi,yBev,pz+hi], [px+hi,yBotH,pz+hi], [px-hi,yBotH,pz+hi], [px-hi,yBev,pz+hi]);
          pq(gD, [px-hi,yBev,pz+hi], [px-hi,yBotH,pz+hi], [px-hi,yBotH,pz-hi], [px-hi,yBev,pz-hi]);
          pq(gD, [px+hi,yBev,pz-hi], [px+hi,yBotH,pz-hi], [px+hi,yBotH,pz+hi], [px+hi,yBev,pz+hi]);
          pq(gD, [px-hi,yBotH,pz-hi], [px-hi,yBotH,pz+hi], [px+hi,yBotH,pz+hi], [px+hi,yBotH,pz-hi]);
        }
      }
      var c0 = gH.length / 3, c1 = gB.length / 3, c2 = gD.length / 3;
      var pos = new Float32Array(gH.length + gB.length + gD.length);
      pos.set(gH, 0); pos.set(gB, gH.length); pos.set(gD, gH.length + gB.length);
      var geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      geo.addGroup(0, c0, 0); geo.addGroup(c0, c1, 1); geo.addGroup(c0 + c1, c2, 2);
      geo.computeVertexNormals();
      var mesh = new THREE.Mesh(geo, [
        makeStandardMat('#23272d', mOpts({ roughness: 0.58, metalness: 0.06 }), clippingPlanes),
        makeStandardMat('#484e57', mOpts({ roughness: 0.30, metalness: 0.16 }), clippingPlanes),
        makeStandardMat('#07080a', mOpts({ roughness: 0.96, metalness: 0.0 }), clippingPlanes)
      ]);
      mesh.position.set(xCenter, yTop, zCenter);
      mesh.castShadow = !isTrans;
      mesh.receiveShadow = true;
      megaRoot.add(mesh);
    }
    addFemaleHeaderGrid(10, 1, -2.26, -2.38);
    addFemaleHeaderGrid(8, 1,   0.16, -2.38);
    addFemaleHeaderGrid(8, 1,   2.36, -2.38);
    addFemaleHeaderGrid(8, 1,  -1.84,  2.38);
    addFemaleHeaderGrid(8, 1,   0.32,  2.38);
    addFemaleHeaderGrid(8, 1,   2.46,  2.38);
    addFemaleHeaderGrid(2, 18,  4.34,  0.0);

    // 4. AMS1117 5.0, two 47 25V electrolytic caps, 12 MHz crystal, CH340G, LM358, 4 LEDs
    var regBody = boxMesh(0.36, 0.16, 0.62, '#1f2328', mOpts({ roughness: 0.52 }), clippingPlanes);
    regBody.position.set(-4.40, yTop + 0.08, 0.58);
    megaRoot.add(regBody);

    var capTopMat = makeStandardMat('#ffffff', mOpts({ map: getUnoCapTopTexture(), metalness: 0.55, roughness: 0.26 }), clippingPlanes);
    [-3.60, -2.92].forEach(function (cx) {
      var cBase = boxMesh(0.60, 0.08, 0.60, '#1c2026', mOpts({ roughness: 0.65 }), clippingPlanes);
      cBase.position.set(cx, yTop + 0.04, 1.54);
      megaRoot.add(cBase);
      var cCan = cylMesh(0.285, 0.285, 0.50, 20, '#d2d9e0', mOpts({ metalness: 0.80, roughness: 0.24 }), clippingPlanes);
      cCan.position.set(cx, yTop + 0.33, 1.54);
      megaRoot.add(cCan);
      var cTop = new THREE.Mesh(new THREE.CircleGeometry(0.275, 20), capTopMat);
      cTop.rotation.x = -Math.PI / 2;
      cTop.position.set(cx, yTop + 0.584, 1.54);
      megaRoot.add(cTop);
    });

    var metalMat = makeStandardMat('#d5dce3', mOpts({ metalness: 0.86, roughness: 0.22 }), clippingPlanes);
    var xtalMid = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.28, 0.38), metalMat);
    xtalMid.position.set(-2.65, yTop + 0.14, -1.10);
    megaRoot.add(xtalMid);
    [-0.31, 0.31].forEach(function (ox) {
      var endC = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.19, 0.28, 14), metalMat);
      endC.position.set(-2.65 + ox, yTop + 0.14, -1.10);
      megaRoot.add(endC);
    });

    var ch340 = boxMesh(1.00, 0.14, 0.46, '#1c2026', mOpts({ roughness: 0.5 }), clippingPlanes);
    ch340.position.set(-2.65, yTop + 0.07, -0.35);
    megaRoot.add(ch340);
    var lm358 = boxMesh(0.52, 0.12, 0.36, '#1c2026', mOpts({ roughness: 0.5 }), clippingPlanes);
    lm358.position.set(-2.65, yTop + 0.06, 0.80);
    megaRoot.add(lm358);

    [
      { z: -0.88, col: '#ffd43b' },
      { z: -0.47, col: '#ffd43b' },
      { z:  0.24, col: '#f8f9fa' },
      { z:  0.65, col: '#51cf66', em: '#40c057' }
    ].forEach(function (ld) {
      var led = boxMesh(0.18, 0.07, 0.11, ld.col, mOpts(ld.em ? { emissive: ld.em, emissiveIntensity: 0.45 } : {}), clippingPlanes);
      led.position.set(-1.68, yTop + 0.035, ld.z);
      megaRoot.add(led);
    });

    // 5. Center 100-pin ATMEGA2560 TQFP-100
    var mcuSide = makeStandardMat('#1e2228', mOpts({ roughness: 0.5 }), clippingPlanes);
    var mcuTop  = makeStandardMat('#ffffff', mOpts({ map: getMegaMcuTopTexture(), roughness: 0.45 }), clippingPlanes);
    var mcu = new THREE.Mesh(new THREE.BoxGeometry(1.50, 0.14, 1.50), [mcuSide, mcuSide, mcuTop, mcuSide, mcuSide, mcuSide]);
    mcu.position.set(0.02, yTop + 0.07, -0.10);
    mcu.castShadow = !isTrans;
    megaRoot.add(mcu);
    // 4-side silver gull-wing pin strips
    [
      [0.02, -0.90, 1.38, 0.10], [0.02, 0.70, 1.38, 0.10],
      [-0.78, -0.10, 0.10, 1.38], [0.82, -0.10, 0.10, 1.38]
    ].forEach(function (ps) {
      var strip = new THREE.Mesh(new THREE.BoxGeometry(ps[2], 0.045, ps[3]), metalMat);
      strip.position.set(ps[0], yTop + 0.022, ps[1]);
      megaRoot.add(strip);
    });

    // 6. Center-right 2×3 ICSP male header + right-adjacent red RESET tactile switch
    var icspBase = boxMesh(0.508, 0.25, 0.762, '#171a1f', mOpts({ roughness: 0.55 }), clippingPlanes);
    icspBase.position.set(1.52, yTop + 0.125, 0.06);
    megaRoot.add(icspBase);
    for (var ix = 0; ix < 2; ix++) {
      for (var iz = 0; iz < 3; iz++) {
        var pin = new THREE.Mesh(new THREE.BoxGeometry(0.064, 0.74, 0.064), metalMat);
        pin.position.set(1.52 + (ix - 0.5) * 0.254, yTop + 0.37, 0.06 + (iz - 1) * 0.254);
        megaRoot.add(pin);
      }
    }

    var rstBase = boxMesh(0.60, 0.24, 0.60, '#ced4da', mOpts({ metalness: 0.72, roughness: 0.3 }), clippingPlanes);
    rstBase.position.set(2.48, yTop + 0.12, 0.06);
    megaRoot.add(rstBase);
    var rstBtn = cylMesh(0.16, 0.16, 0.16, 16, '#a84a3b', mOpts({ roughness: 0.45 }), clippingPlanes);
    rstBtn.position.set(2.48, yTop + 0.28, 0.06);
    megaRoot.add(rstBtn);
  }

  var _rpi4TopTex = null;

  var _rpi4BotTex = null;

  function getRpi4TopTexture() {
    if (_rpi4TopTex) return _rpi4TopTex;
    var CW = 1024, CH = 675;
    var W = 8.5, D = 5.6;
    var toX = function (x) { return ((x + W / 2) / W) * CW; };
    var toY = function (z) { return ((z + D / 2) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    // Classic Raspberry Pi emerald/forest green solder mask
    ctx.fillStyle = '#267339';
    ctx.fillRect(0, 0, CW, CH);

    // Subtle light-green PCB traces
    ctx.save();
    ctx.strokeStyle = '#318C47';
    ctx.lineWidth = 4.2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    [
      [[-3.3, -1.6], [-1.5, -1.6], [-1.0, -1.1], [0.5, -1.1]],
      [[-3.2, -0.4], [-1.8, -0.4], [-1.2, 0.2], [0.6, 0.2]],
      [[0.6, -0.8], [1.6, -0.8], [2.2, -1.4], [3.0, -1.4]],
      [[0.7, 0.3], [1.8, 0.3], [2.3, 0.9], [3.2, 0.9]],
      [[-2.5, 1.3], [-1.4, 1.3], [-0.9, 1.8], [0.8, 1.8]],
      [[-1.8, -2.2], [-1.8, -1.3]],
      [[-0.8, -2.2], [-0.8, -1.3]],
      [[0.2, -2.2], [0.2, -1.3]]
    ].forEach(function (t) {
      ctx.beginPath();
      ctx.moveTo(toX(t[0][0]), toY(t[0][1]));
      for (var i = 1; i < t.length; i++) ctx.lineTo(toX(t[i][0]), toY(t[i][1]));
      ctx.stroke();
    });
    ctx.restore();

    // 4 gold-plated M2.5 mounting hole rings (official 58×49 mm spacing)
    [
      [-3.90, -2.45], [1.90, -2.45],
      [-3.90,  2.45], [1.90,  2.45]
    ].forEach(function (h) {
      ctx.beginPath();
      ctx.arc(toX(h[0]), toY(h[1]), toS(0.22), 0, Math.PI * 2);
      ctx.fillStyle = '#D4AF37';
      ctx.fill();
      ctx.strokeStyle = '#9a7b1c';
      ctx.lineWidth = 2.6;
      ctx.stroke();
    });

    // RUN / GLOBAL_EN 3-pin pad box
    ctx.strokeStyle = '#f8fafc';
    ctx.lineWidth = 2.2;
    ctx.strokeRect(toX(-3.00), toY(0.55), toS(0.28), toS(0.66));
    [0.66, 0.88, 1.10].forEach(function (pz) {
      ctx.beginPath();
      ctx.arc(toX(-2.86), toY(pz), toS(0.072), 0, Math.PI * 2);
      ctx.fillStyle = '#D4AF37';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(toX(-2.86), toY(pz), toS(0.032), 0, Math.PI * 2);
      ctx.fillStyle = '#184a26';
      ctx.fill();
    });

    // White Raspberry Pi logo (left-center below RF shield)
    var lx = toX(-2.40), ly = toY(0.02);
    ctx.save();
    ctx.strokeStyle = '#f8fafc';
    ctx.lineWidth = 4.5;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.ellipse(lx, ly + 10, 28, 32, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(lx - 11, ly - 30, 11, 0, Math.PI * 2);
    ctx.arc(lx + 11, ly - 30, 11, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(lx - 10, ly - 4, 8, 0, Math.PI * 2);
    ctx.arc(lx + 10, ly - 4, 8, 0, Math.PI * 2);
    ctx.arc(lx, ly + 12, 8.5, 0, Math.PI * 2);
    ctx.arc(lx - 14, ly + 16, 7.5, 0, Math.PI * 2);
    ctx.arc(lx + 14, ly + 16, 7.5, 0, Math.PI * 2);
    ctx.arc(lx, ly + 28, 8, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();

    // Boxed GPIO label & silkscreen text
    ctx.fillStyle = '#f8fafc';
    ctx.strokeStyle = '#f8fafc';
    ctx.lineWidth = 2.4;
    ctx.strokeRect(toX(-1.35), toY(-2.07), toS(0.76), toS(0.26));
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = 'bold 18px "Segoe UI", Arial, sans-serif';
    ctx.fillText('GPIO', toX(-0.97), toY(-1.94));
    ctx.font = 'bold 20px "Segoe UI", Arial, sans-serif';
    ctx.fillText('Raspberry Pi 4 Model B', toX(0.50), toY(-1.95));
    ctx.font = '600 14px "Segoe UI", Arial, sans-serif';
    ctx.fillText('© Raspberry Pi 2018', toX(0.50), toY(-1.72));

    ctx.font = 'bold 16px "Segoe UI", Arial, sans-serif';
    ctx.fillText('PoE', toX(1.90), toY(-1.30));
    ctx.fillText('USB3', toX(2.15), toY(0.28));

    // Left vertical DISPLAY label
    ctx.save();
    ctx.translate(toX(-3.26), toY(0.05));
    ctx.rotate(-Math.PI / 2);
    ctx.font = 'bold 18px "Segoe UI", Arial, sans-serif';
    ctx.fillText('DISPLAY', 0, 0);
    ctx.restore();

    // RUN / GLOBAL_EN labels
    ctx.textAlign = 'left';
    ctx.font = 'bold 13px "Segoe UI", Arial, sans-serif';
    ctx.fillText('RUN', toX(-2.62), toY(0.66));
    ctx.fillText('GLOBAL_EN', toX(-2.62), toY(1.10));

    // Center-bottom regulatory marks
    ctx.textAlign = 'center';
    ctx.font = '800 22px "Segoe UI", Arial, sans-serif';
    ctx.fillText('HDMI', toX(-0.75), toY(0.82));
    ctx.font = '800 24px "Segoe UI", Arial, sans-serif';
    ctx.fillText('FC', toX(-1.18), toY(1.22));
    ctx.fillText('CE', toX(-0.32), toY(1.22));
    ctx.font = '600 16px "Segoe UI", Arial, sans-serif';
    ctx.fillText('Made in the UK', toX(-0.75), toY(1.62));

    // Bottom & camera port labels
    ctx.font = 'bold 16px "Segoe UI", Arial, sans-serif';
    ctx.fillText('POWER IN', toX(-2.85), toY(2.05));
    ctx.fillText('HDMI0', toX(-1.45), toY(2.10));
    ctx.fillText('HDMI1', toX(-0.10), toY(2.10));
    ctx.fillText('CAMERA', toX(0.65), toY(0.54));
    ctx.fillText('A/V', toX(1.30), toY(1.60));
    ctx.font = 'bold 13px "Segoe UI", Arial, sans-serif';
    ctx.fillText('PWR', toX(-3.98), toY(1.75));
    ctx.fillText('ACT', toX(-3.98), toY(2.02));

    _rpi4TopTex = makeSharedCanvasTex(canvas);
    return _rpi4TopTex;
  }

  function getRpi4BottomTexture() {
    if (_rpi4BotTex) return _rpi4BotTex;
    var CW = 1024, CH = 675;
    var W = 8.5, D = 5.6;
    var toX = function (x) { return (1 - (x + W / 2) / W) * CW; };
    var toY = function (z) { return ((z + D / 2) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#216331';
    ctx.fillRect(0, 0, CW, CH);

    ctx.strokeStyle = '#2B7A3E';
    ctx.lineWidth = 3.6;
    ctx.beginPath();
    ctx.moveTo(toX(-3.2), toY(-1.2)); ctx.lineTo(toX(2.4), toY(-1.2));
    ctx.moveTo(toX(-3.2), toY(0.8));  ctx.lineTo(toX(2.6), toY(0.8));
    ctx.stroke();

    function solderPad(x, z, r, sq) {
      var pr = toS(r || 0.085);
      ctx.fillStyle = '#D4AF37';
      if (sq) {
        ctx.fillRect(toX(x) - pr, toY(z) - pr, pr * 2, pr * 2);
      } else {
        ctx.beginPath();
        ctx.arc(toX(x), toY(z), pr, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(toX(x), toY(z), pr * 0.42, 0, Math.PI * 2);
      ctx.fillStyle = '#184a26';
      ctx.fill();
    }

    // 40-pin GPIO bottom solder pads (square Pin 1)
    for (var col = 0; col < 20; col++) {
      var gx = -1.00 - 9.5 * 0.254 + col * 0.254;
      solderPad(gx, -2.45 + 0.127, 0.082, col === 0); // odd row (Pin 1 square)
      solderPad(gx, -2.45 - 0.127, 0.082, false);     // even row
    }

    // PoE 2×2 solder pads
    [-0.127, 0.127].forEach(function (ox) {
      [-0.127, 0.127].forEach(function (oz) {
        solderPad(1.90 + ox, -1.72 + oz, 0.08, false);
      });
    });

    // Large Ethernet & USB mechanical anchor solder pads
    [
      [2.65, -2.25], [2.65, -1.05], [3.75, -2.25], [3.75, -1.05],
      [2.85, -0.35], [2.85,  0.85], [3.85, -0.35], [3.85,  0.85],
      [2.85,  1.25], [2.85,  2.45], [3.85,  1.25], [3.85,  2.45]
    ].forEach(function (pt) {
      solderPad(pt[0], pt[1], 0.14, false);
    });

    // Gold mounting rings
    [[-3.90, -2.45], [1.90, -2.45], [-3.90, 2.45], [1.90, 2.45]].forEach(function (h) {
      ctx.beginPath();
      ctx.arc(toX(h[0]), toY(h[1]), toS(0.22), 0, Math.PI * 2);
      ctx.fillStyle = '#D4AF37';
      ctx.fill();
    });

    ctx.fillStyle = 'rgba(248, 250, 252, 0.72)';
    ctx.font = 'bold 28px "Segoe UI", Arial, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('RASPBERRY PI 4 MODEL B', toX(-0.4), toY(-0.15));

    _rpi4BotTex = makeSharedCanvasTex(canvas);
    return _rpi4BotTex;
  }

  function buildRaspberryPi4(item, group, clippingPlanes) {
    var w = Math.max(0.5, Number(item.sx) || 8.5);
    var h = Math.max(0.3, Number(item.sy) || 1.95);
    var d = Math.max(0.5, Number(item.sz) || 5.6);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var W = 8.5, D = 5.6, H = 1.95;
    var pcbT = 0.15;
    var yBot = -H / 2 + 0.25; // -0.725 (0.25 cm underside clearance for MicroSD slot)
    var yTop = yBot + pcbT;   // -0.575

    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    // 1. Rounded-corner PCB (85 × 56 mm, corner radius 3 mm)
    var hw = W / 2, hd = D / 2, cr = 0.30;
    var shape = new THREE.Shape();
    shape.moveTo(-hw + cr, -hd);
    shape.lineTo( hw - cr, -hd);
    shape.absarc( hw - cr, -hd + cr, cr, -Math.PI / 2, 0, false);
    shape.lineTo( hw,  hd - cr);
    shape.absarc( hw - cr,  hd - cr, cr, 0, Math.PI / 2, false);
    shape.lineTo(-hw + cr,  hd);
    shape.absarc(-hw + cr,  hd - cr, cr, Math.PI / 2, Math.PI, false);
    shape.lineTo(-hw, -hd + cr);
    shape.absarc(-hw + cr, -hd + cr, cr, Math.PI, Math.PI * 1.5, false);

    var holePts = [
      [-3.90, -2.45], [1.90, -2.45],
      [-3.90,  2.45], [1.90,  2.45]
    ];
    holePts.forEach(function (hp) {
      var p = new THREE.Path();
      p.absarc(hp[0], -hp[1], 0.135, 0, Math.PI * 2, true);
      shape.holes.push(p);
    });

    var pcbGeo = new THREE.ExtrudeGeometry(shape, { depth: pcbT, bevelEnabled: false, curveSegments: 14 });
    pcbGeo.rotateX(-Math.PI / 2);
    var pcbMesh = new THREE.Mesh(pcbGeo, makeStandardMat('#267339', mOpts({ roughness: 0.44, metalness: 0.08 }), clippingPlanes));
    pcbMesh.position.y = yBot;
    pcbMesh.castShadow = !isTrans;
    pcbMesh.receiveShadow = true;
    root.add(pcbMesh);

    // Top UV silkscreen cap
    var topGeo = new THREE.ShapeGeometry(shape, 14);
    var tPos = topGeo.attributes.position, tUv = topGeo.attributes.uv;
    for (var ti = 0; ti < tPos.count; ti++) {
      tUv.setXY(ti, (tPos.getX(ti) + W / 2) / W, (tPos.getY(ti) + D / 2) / D);
    }
    tUv.needsUpdate = true;
    topGeo.rotateX(-Math.PI / 2);
    var topCap = new THREE.Mesh(topGeo, makeStandardMat('#ffffff', mOpts({
      map: getRpi4TopTexture(), roughness: 0.38, metalness: 0.06
    }), clippingPlanes));
    topCap.position.y = yTop + 0.004;
    topCap.receiveShadow = true;
    root.add(topCap);

    // Bottom UV silkscreen cap (flipped winding)
    var botGeo = new THREE.ShapeGeometry(shape, 14);
    var bPos = botGeo.attributes.position, bUv = botGeo.attributes.uv;
    for (var bi = 0; bi < bPos.count; bi++) {
      bUv.setXY(bi, 1 - (bPos.getX(bi) + W / 2) / W, (bPos.getY(bi) + D / 2) / D);
    }
    bUv.needsUpdate = true;
    botGeo.rotateX(-Math.PI / 2);
    if (botGeo.index) {
      var idx = botGeo.index.array;
      for (var ii = 0; ii < idx.length; ii += 3) {
        var tmp = idx[ii + 1]; idx[ii + 1] = idx[ii + 2]; idx[ii + 2] = tmp;
      }
      botGeo.index.needsUpdate = true;
    }
    botGeo.computeVertexNormals();
    var botCap = new THREE.Mesh(botGeo, makeStandardMat('#ffffff', mOpts({
      map: getRpi4BottomTexture(), roughness: 0.46, metalness: 0.05
    }), clippingPlanes));
    botCap.position.y = yBot - 0.004;
    root.add(botCap);

    // Gold hole plating cylinders
    var goldRingMat = makeStandardMat('#D4AF37', mOpts({ metalness: 0.85, roughness: 0.25, side: THREE.DoubleSide }), clippingPlanes);
    holePts.forEach(function (hp) {
      var ring = new THREE.Mesh(new THREE.CylinderGeometry(0.137, 0.137, pcbT + 0.008, 16, 1, true), goldRingMat);
      ring.position.set(hp[0], yBot + pcbT / 2, hp[1]);
      root.add(ring);
    });

    var silverMat = makeStandardMat('#d5dce3', mOpts({ metalness: 0.84, roughness: 0.24 }), clippingPlanes);
    var goldPinMat = makeStandardMat('#e2c15a', mOpts({ metalness: 0.90, roughness: 0.20 }), clippingPlanes);
    var blkMat = makeStandardMat('#1b1f24', mOpts({ roughness: 0.56 }), clippingPlanes);

    // 2. Right-edge tall ports (protruding ~0.22 cm past x = +4.25)
    // Gigabit Ethernet RJ45 (h = 1.35)
    var eth = new THREE.Mesh(new THREE.BoxGeometry(2.12, 1.35, 1.60), silverMat);
    eth.position.set(3.41, yTop + 0.675, -1.65);
    eth.castShadow = !isTrans;
    eth.receiveShadow = true;
    root.add(eth);
    var ethCav = boxMesh(0.18, 0.92, 1.18, '#101418', mOpts({ roughness: 0.9 }), clippingPlanes);
    ethCav.position.set(4.40, yTop + 0.65, -1.65);
    root.add(ethCav);
    var ethLedG = boxMesh(0.08, 0.14, 0.18, '#40c057', mOpts({ emissive: '#40c057', emissiveIntensity: 0.45 }), clippingPlanes);
    ethLedG.position.set(4.44, yTop + 1.18, -2.26);
    root.add(ethLedG);
    var ethLedA = boxMesh(0.08, 0.14, 0.18, '#fab005', mOpts({ emissive: '#fab005', emissiveIntensity: 0.4 }), clippingPlanes);
    ethLedA.position.set(4.44, yTop + 1.18, -1.04);
    root.add(ethLedA);

    function addDualUsbStack(cz, tongueColor) {
      var body = new THREE.Mesh(new THREE.BoxGeometry(1.78, 1.55, 1.34), silverMat);
      body.position.set(3.58, yTop + 0.775, cz);
      body.castShadow = !isTrans;
      body.receiveShadow = true;
      root.add(body);
      [0.42, 1.12].forEach(function (hy) {
        var cav = boxMesh(0.16, 0.50, 1.06, '#0d1014', mOpts({ roughness: 0.9 }), clippingPlanes);
        cav.position.set(4.41, yTop + hy, cz);
        root.add(cav);
        var tongue = boxMesh(0.18, 0.16, 0.88, tongueColor, mOpts({ roughness: 0.38 }), clippingPlanes);
        tongue.position.set(4.39, yTop + hy + 0.08, cz);
        root.add(tongue);
      });
    }
    addDualUsbStack(0.25, '#1971c2'); // Dual USB 3.0 (blue tongues)
    addDualUsbStack(1.85, '#212529'); // Dual USB 2.0 (black tongues)

    // 3. Top 40-pin (2×20) GPIO gold male pin header (h = 0.85) + PoE 2×2
    function addGoldHeader(xc, zc, colsX, rowsZ) {
      var p = 0.254;
      var base = new THREE.Mesh(new THREE.BoxGeometry(colsX * p, 0.25, rowsZ * p), blkMat);
      base.position.set(xc, yTop + 0.125, zc);
      base.castShadow = !isTrans;
      root.add(base);
      var pinGeo = new THREE.BoxGeometry(0.064, 0.85, 0.064);
      for (var ix = 0; ix < colsX; ix++) {
        for (var iz = 0; iz < rowsZ; iz++) {
          var px = xc - ((colsX - 1) * p) / 2 + ix * p;
          var pz = zc - ((rowsZ - 1) * p) / 2 + iz * p;
          var pin = new THREE.Mesh(pinGeo, goldPinMat);
          pin.position.set(px, yTop + 0.425, pz);
          root.add(pin);
        }
      }
    }
    addGoldHeader(-1.00, -2.45, 20, 2);
    addGoldHeader( 1.90, -1.72,  2, 2);

    // 4. Center chips (SoC, LPDDR4 RAM, RF shield, PMIC + inductor, GbE PHY, VIA VL805)
    var socSub = boxMesh(1.48, 0.09, 1.48, '#262b33', mOpts({ roughness: 0.6 }), clippingPlanes);
    socSub.position.set(-0.80, yTop + 0.045, -0.15);
    root.add(socSub);
    var socLid = new THREE.Mesh(new THREE.BoxGeometry(1.30, 0.16, 1.30), silverMat);
    socLid.position.set(-0.80, yTop + 0.16, -0.15);
    socLid.castShadow = !isTrans;
    root.add(socLid);

    var ram = boxMesh(0.92, 0.14, 1.36, '#1d2127', mOpts({ roughness: 0.52 }), clippingPlanes);
    ram.position.set(0.55, yTop + 0.07, -0.10);
    root.add(ram);

    var rfCan = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.24, 1.08), silverMat);
    rfCan.position.set(-2.45, yTop + 0.12, -1.25);
    rfCan.castShadow = !isTrans;
    root.add(rfCan);

    var pmic = boxMesh(0.50, 0.10, 0.50, '#1d2127', mOpts({ roughness: 0.5 }), clippingPlanes);
    pmic.position.set(-2.65, yTop + 0.05, 1.45);
    root.add(pmic);
    var inductor = boxMesh(0.38, 0.18, 0.38, '#3f4650', mOpts({ roughness: 0.58 }), clippingPlanes);
    inductor.position.set(-2.05, yTop + 0.09, 1.45);
    root.add(inductor);

    var phy = boxMesh(0.58, 0.10, 0.58, '#1d2127', mOpts({ roughness: 0.5 }), clippingPlanes);
    phy.position.set(1.52, yTop + 0.05, -0.95);
    root.add(phy);

    var via = boxMesh(0.76, 0.10, 0.76, '#1d2127', mOpts({ roughness: 0.5 }), clippingPlanes);
    via.position.set(1.55, yTop + 0.05, 0.28);
    root.add(via);

    // 5. Left DSI (DISPLAY) & bottom-center vertical CSI (CAMERA) connectors
    var dsiBody = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.54, 1.62), blkMat);
    dsiBody.position.set(-3.76, yTop + 0.27, 0.05);
    root.add(dsiBody);
    var dsiLatch = boxMesh(0.18, 0.58, 1.54, '#f1f5f9', mOpts({ roughness: 0.45 }), clippingPlanes);
    dsiLatch.position.set(-3.90, yTop + 0.29, 0.05);
    root.add(dsiLatch);

    var csiBody = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.54, 1.58), blkMat);
    csiBody.position.set(0.65, yTop + 0.27, 1.52);
    root.add(csiBody);
    var csiLatch = boxMesh(0.18, 0.58, 1.50, '#f1f5f9', mOpts({ roughness: 0.45 }), clippingPlanes);
    csiLatch.position.set(0.79, yTop + 0.29, 1.52);
    root.add(csiLatch);

    // 6. Bottom protruding ports: USB-C, micro-HDMI × 2, 3.5 mm A/V jack, PWR/ACT LEDs
    var usbc = new THREE.Mesh(new THREE.BoxGeometry(0.88, 0.34, 0.72), silverMat);
    usbc.position.set(-2.85, yTop + 0.17, 2.55);
    root.add(usbc);
    var usbcCav = boxMesh(0.64, 0.16, 0.08, '#101418', mOpts({ roughness: 0.9 }), clippingPlanes);
    usbcCav.position.set(-2.85, yTop + 0.17, 2.90);
    root.add(usbcCav);

    [-1.45, -0.10].forEach(function (hx) {
      var hdmi = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.28, 0.60), silverMat);
      hdmi.position.set(hx, yTop + 0.14, 2.60);
      root.add(hdmi);
      var hCav = boxMesh(0.48, 0.12, 0.08, '#101418', mOpts({ roughness: 0.9 }), clippingPlanes);
      hCav.position.set(hx, yTop + 0.14, 2.89);
      root.add(hCav);
    });

    var avBody = new THREE.Mesh(new THREE.BoxGeometry(0.66, 0.62, 1.06), blkMat);
    avBody.position.set(1.30, yTop + 0.31, 2.28);
    root.add(avBody);
    var avBarrel = cylMesh(0.24, 0.24, 0.34, 16, '#2b303a', mOpts({ roughness: 0.45 }), clippingPlanes);
    avBarrel.rotation.x = Math.PI / 2;
    avBarrel.position.set(1.30, yTop + 0.31, 2.92);
    root.add(avBarrel);
    var avRing = cylMesh(0.16, 0.16, 0.05, 16, '#ced4da', mOpts({ metalness: 0.85, roughness: 0.25 }), clippingPlanes);
    avRing.rotation.x = Math.PI / 2;
    avRing.position.set(1.30, yTop + 0.31, 3.09);
    root.add(avRing);

    var pwrLed = boxMesh(0.18, 0.08, 0.12, '#ff4d4f', mOpts({ emissive: '#e03131', emissiveIntensity: 0.55 }), clippingPlanes);
    pwrLed.position.set(-3.55, yTop + 0.04, 1.75);
    root.add(pwrLed);
    var actLed = boxMesh(0.18, 0.08, 0.12, '#40c057', mOpts({ emissive: '#2f9e44', emissiveIntensity: 0.55 }), clippingPlanes);
    actLed.position.set(-3.55, yTop + 0.04, 2.02);
    root.add(actLed);

    // 7. Underside silver MicroSD card slot + protruding blue MicroSD card
    var sdSlot = new THREE.Mesh(new THREE.BoxGeometry(1.42, 0.24, 1.24), silverMat);
    sdSlot.position.set(-3.55, yBot - 0.12, 0.05);
    sdSlot.castShadow = !isTrans;
    root.add(sdSlot);
    var sdCard = boxMesh(0.36, 0.08, 0.96, '#228be6', mOpts({ roughness: 0.38, metalness: 0.1 }), clippingPlanes);
    sdCard.position.set(-4.33, yBot - 0.13, 0.05);
    root.add(sdCard);
  }

  var _ppdFrontTex = null;

  var _ppdBackTex  = null;

  var _ppdCapTex   = null;

  var _ppdStampTex = null;

  function getPpd42FrontTexture() {
    if (_ppdFrontTex) return _ppdFrontTex;
    var CW = 512, CH = 686;
    var W = 4.4, H = 5.9;
    var toX = function (x) { return ((x + W / 2) / W) * CW; };
    var toY = function (y) { return (1 - (y + H / 2) / H) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    // Warm phenolic beige CEM-1 solder mask
    ctx.fillStyle = '#C7B87D';
    ctx.fillRect(0, 0, CW, CH);

    // Subtle trace lines
    ctx.strokeStyle = '#B6A569';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(toX(-1.4), toY(1.8)); ctx.lineTo(toX(-0.9), toY(1.8));
    ctx.moveTo(toX(-1.4), toY(1.3)); ctx.lineTo(toX(-0.9), toY(1.3));
    ctx.moveTo(toX(1.35), toY(0.9)); ctx.lineTo(toX(1.90), toY(0.9));
    ctx.lineTo(toX(1.90), toY(-1.8));
    ctx.stroke();

    // Mounting hole ring
    ctx.beginPath();
    ctx.arc(toX(1.68), toY(0.35), toS(0.31), 0, Math.PI * 2);
    ctx.fillStyle = '#D8D0A8';
    ctx.fill();
    ctx.strokeStyle = '#8F824F';
    ctx.lineWidth = 3;
    ctx.stroke();

    // Silkscreen texts (dark brown phenolic ink)
    ctx.fillStyle = '#3B3420';
    ctx.strokeStyle = '#3B3420';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    ctx.font = 'bold 18px "Segoe UI", Arial, sans-serif';
    ctx.fillText('SL2', toX(-1.76), toY(2.42));
    ctx.font = 'bold 17px "Segoe UI", Arial, sans-serif';
    ctx.fillText('5', toX(-1.26), toY(1.98));
    ctx.fillText('1', toX(-1.26), toY(0.98));
    ctx.save();
    ctx.translate(toX(-1.24), toY(1.48));
    ctx.rotate(-Math.PI / 2);
    ctx.font = 'bold 18px "Segoe UI", Arial, sans-serif';
    ctx.fillText('CN1', 0, 0);
    ctx.restore();

    ctx.font = 'bold 16px "Segoe UI", Arial, sans-serif';
    ctx.fillText('VR', toX(-0.22), toY(1.18));

    ctx.lineWidth = 2.2;
    ctx.strokeRect(toX(1.66), toY(1.56), toS(0.42), toS(0.22));
    ctx.font = 'bold 15px "Segoe UI", Arial, sans-serif';
    ctx.fillText('PbF', toX(1.87), toY(1.45));
    ctx.fillText('RoHS', toX(1.87), toY(1.18));
    ctx.fillText('SL1', toX(1.87), toY(0.90));

    ctx.font = '800 20px "Segoe UI", Arial, sans-serif';
    ctx.fillText('SH', toX(1.70), toY(-0.14));

    // Unpopulated C8 capacitor footprint
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.arc(toX(1.70), toY(-2.06), toS(0.24), 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = 'rgba(59, 52, 32, 0.25)';
    ctx.beginPath();
    ctx.arc(toX(1.70), toY(-2.06), toS(0.24), Math.PI * 0.5, Math.PI * 1.5);
    ctx.fill();
    ctx.fillStyle = '#3B3420';
    ctx.font = 'bold 16px "Segoe UI", Arial, sans-serif';
    ctx.fillText('C8', toX(1.70), toY(-2.46));
    ctx.fillText('5', toX(2.04), toY(-2.70));

    _ppdFrontTex = makeSharedCanvasTex(canvas);
    return _ppdFrontTex;
  }

  function getPpd42BackTexture() {
    if (_ppdBackTex) return _ppdBackTex;
    var CW = 512, CH = 686;
    var W = 4.4, H = 5.9;
    // Looking at back (-Z): +X is left, -X is right
    var toX = function (x) { return (1 - (x + W / 2) / W) * CW; };
    var toY = function (y) { return (1 - (y + H / 2) / H) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    // Classic green solder mask rear side
    ctx.fillStyle = '#2D6E3E';
    ctx.fillRect(0, 0, CW, CH);

    // Copper traces
    ctx.strokeStyle = '#3D8C51';
    ctx.lineWidth = 4.5;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    [
      [[-1.8, 1.8], [-0.4, 1.8], [0.0, 1.4], [0.0, 0.3]],
      [[-1.8, 1.5], [-0.6, 1.5], [-0.2, 1.1], [-0.2, 0.3]],
      [[-1.8, 1.2], [-0.9, 1.2], [-0.4, 0.7], [-0.4, -0.5]],
      [[-0.8, 0.2], [-0.8, -1.2], [0.8, -1.2], [0.8, -2.0]],
      [[0.4, 0.4], [1.2, 0.4], [1.2, -1.5], [-0.2, -1.5]]
    ].forEach(function (t) {
      ctx.beginPath();
      ctx.moveTo(toX(t[0][0]), toY(t[0][1]));
      for (var i = 1; i < t.length; i++) ctx.lineTo(toX(t[i][0]), toY(t[i][1]));
      ctx.stroke();
    });

    function pad(x, y, r) {
      ctx.beginPath();
      ctx.arc(toX(x), toY(y), toS(r || 0.08), 0, Math.PI * 2);
      ctx.fillStyle = '#cfd6de';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(toX(x), toY(y), toS((r || 0.08) * 0.4), 0, Math.PI * 2);
      ctx.fillStyle = '#495057';
      ctx.fill();
    }

    // CN1 solder pads
    for (var i = 0; i < 5; i++) pad(-1.76, 1.98 - i * 0.25, 0.085);
    // VR & Cap solder pads
    [[-0.75, 2.15], [-0.55, 2.00], [-0.75, 1.85], [-0.75, 1.35], [-0.55, 1.20], [-0.75, 1.05]].forEach(function (p) { pad(p[0], p[1], 0.075); });
    pad(-0.18, 2.40, 0.085);
    pad( 0.06, 2.40, 0.085);

    // Mounting hole ring
    ctx.beginPath();
    ctx.arc(toX(1.68), toY(0.35), toS(0.31), 0, Math.PI * 2);
    ctx.fillStyle = '#cfd6de';
    ctx.fill();

    ctx.fillStyle = 'rgba(248, 250, 252, 0.72)';
    ctx.font = 'bold 20px monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('SHINYEI PPD42', toX(0), toY(-2.05));

    _ppdBackTex = makeSharedCanvasTex(canvas);
    return _ppdBackTex;
  }

  function getPpd42CapTexture() {
    if (_ppdCapTex) return _ppdCapTex;
    var canvas = document.createElement('canvas');
    canvas.width = 256;
    canvas.height = 128;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#1F4E46';
    ctx.fillRect(0, 0, 256, 128);
    ctx.fillStyle = '#d8e0e8';
    ctx.fillRect(0, 0, 38, 128);
    ctx.fillStyle = '#e9ecef';
    ctx.font = 'bold 22px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('SUNCON', 146, 36);
    ctx.font = 'bold 20px monospace';
    ctx.fillText('100µF 16V', 146, 72);
    _ppdCapTex = makeSharedCanvasTex(canvas);
    return _ppdCapTex;
  }

  function getPpd42StampTexture() {
    if (_ppdStampTex) return _ppdStampTex;
    var canvas = document.createElement('canvas');
    canvas.width = 128;
    canvas.height = 256;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#15181C';
    ctx.fillRect(0, 0, 128, 256);
    ctx.strokeStyle = '#3A404A';
    ctx.lineWidth = 8;
    ctx.strokeRect(6, 6, 116, 244);
    ctx.save();
    ctx.translate(64, 128);
    ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = '#6C757D';
    ctx.font = '800 48px "Segoe UI", Arial, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('PPD42', 0, 0);
    ctx.restore();
    _ppdStampTex = makeSharedCanvasTex(canvas);
    return _ppdStampTex;
  }

  function buildPPD42NS(item, group, clippingPlanes) {
    var w = Math.max(0.5, Number(item.sx) || 4.4);
    var h = Math.max(0.5, Number(item.sy) || 5.9);
    var d = Math.max(0.3, Number(item.sz) || 1.6);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var W = 4.4, H = 5.9, D = 1.6;
    var pcbT = 0.10;
    var zBack = -D / 2;       // -0.80
    var zFront = zBack + pcbT; // -0.70

    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    // 1. PCB (44 × 59 × 1.0 mm) with Ø 4.5 mm mounting hole at (1.68, 0.35)
    var hw = W / 2, hh = H / 2;
    var pcbShape = new THREE.Shape();
    pcbShape.moveTo(-hw, -hh);
    pcbShape.lineTo( hw, -hh);
    pcbShape.lineTo( hw,  hh);
    pcbShape.lineTo(-hw,  hh);
    pcbShape.closePath();
    var mHole = new THREE.Path();
    mHole.absarc(1.68, 0.35, 0.225, 0, Math.PI * 2, true);
    pcbShape.holes.push(mHole);

    var pcbGeo = new THREE.ExtrudeGeometry(pcbShape, { depth: pcbT, bevelEnabled: false, curveSegments: 16 });
    var pcbMesh = new THREE.Mesh(pcbGeo, makeStandardMat('#B2A268', mOpts({ roughness: 0.62, metalness: 0.04 }), clippingPlanes));
    pcbMesh.position.z = zBack;
    pcbMesh.castShadow = !isTrans;
    pcbMesh.receiveShadow = true;
    root.add(pcbMesh);

    // Front beige phenolic silkscreen face (+Z)
    var fGeo = new THREE.ShapeGeometry(pcbShape, 16);
    var fPos = fGeo.attributes.position, fUv = fGeo.attributes.uv;
    for (var fi = 0; fi < fPos.count; fi++) {
      fUv.setXY(fi, (fPos.getX(fi) + hw) / W, (fPos.getY(fi) + hh) / H);
    }
    fUv.needsUpdate = true;
    var fCap = new THREE.Mesh(fGeo, makeStandardMat('#ffffff', mOpts({
      map: getPpd42FrontTexture(), roughness: 0.56, metalness: 0.02
    }), clippingPlanes));
    fCap.position.z = zFront + 0.004;
    root.add(fCap);

    // Back green solder mask face (-Z, flipped winding)
    var bGeo = new THREE.ShapeGeometry(pcbShape, 16);
    var bPos = bGeo.attributes.position, bUv = bGeo.attributes.uv;
    for (var bi = 0; bi < bPos.count; bi++) {
      bUv.setXY(bi, 1 - (bPos.getX(bi) + hw) / W, (bPos.getY(bi) + hh) / H);
    }
    bUv.needsUpdate = true;
    if (bGeo.index) {
      var idx = bGeo.index.array;
      for (var ii = 0; ii < idx.length; ii += 3) {
        var tmp = idx[ii + 1]; idx[ii + 1] = idx[ii + 2]; idx[ii + 2] = tmp;
      }
      bGeo.index.needsUpdate = true;
    }
    bGeo.computeVertexNormals();
    var bCap = new THREE.Mesh(bGeo, makeStandardMat('#ffffff', mOpts({
      map: getPpd42BackTexture(), roughness: 0.44, metalness: 0.08
    }), clippingPlanes));
    bCap.position.z = zBack - 0.004;
    root.add(bCap);

    // Mounting hole plating cylinder
    var ring = new THREE.Mesh(
      new THREE.CylinderGeometry(0.227, 0.227, pcbT + 0.008, 16, 1, true),
      makeStandardMat('#cfd6de', mOpts({ metalness: 0.72, roughness: 0.3, side: THREE.DoubleSide }), clippingPlanes)
    );
    ring.rotation.x = Math.PI / 2;
    ring.position.set(1.68, 0.35, zBack + pcbT / 2);
    root.add(ring);

    // Rear-side 16-pin black SOIC IC + SMD resistors + through-hole lead pin tips
    var metalMat = makeStandardMat('#cfd6de', mOpts({ metalness: 0.85, roughness: 0.24 }), clippingPlanes);
    var rearIc = boxMesh(0.46, 0.96, 0.14, '#1d2127', mOpts({ roughness: 0.5 }), clippingPlanes);
    rearIc.position.set(-0.20, -0.35, zBack - 0.07);
    root.add(rearIc);
    for (var li = 0; li < 8; li++) {
      var ly = -0.35 - 3.5 * 0.11 + li * 0.11;
      [-0.27, 0.27].forEach(function (ox) {
        var leg = boxMesh(0.12, 0.04, 0.04, '#d8e0e8', mOpts({ metalness: 0.86, roughness: 0.22 }), clippingPlanes);
        leg.position.set(-0.20 + ox, ly, zBack - 0.02);
        root.add(leg);
      });
    }
    for (var ri = 0; ri < 5; ri++) {
      var tip = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.024, 0.12, 8), metalMat);
      tip.rotation.x = Math.PI / 2;
      tip.position.set(-1.76, 1.98 - ri * 0.25, zBack - 0.06);
      root.add(tip);
    }

    // 2. Black Optical Chamber Housing (15 mm tall, subtle mid-height chamfer)
    // Shape uses local (x, y) matching front view (+Y up, +X right)
    var hShape = new THREE.Shape();
    hShape.moveTo(-2.20,  0.68);
    hShape.lineTo(-0.22,  0.68);
    hShape.lineTo(-0.02,  0.90);
    hShape.lineTo( 1.32,  1.05);
    hShape.lineTo( 1.28,  0.90);
    hShape.lineTo( 1.28, -0.32);
    hShape.lineTo( 1.86, -0.32);
    hShape.lineTo( 1.86, -1.46);
    hShape.lineTo( 1.28, -1.46);
    hShape.lineTo( 1.28, -2.95);
    hShape.lineTo(-0.26, -2.95);
    hShape.lineTo(-0.26, -2.62);
    hShape.lineTo(-1.50, -2.62);
    hShape.lineTo(-1.50, -2.95);
    hShape.lineTo(-2.20, -2.95);
    hShape.closePath();

    var blkMat = makeStandardMat('#1B1E23', mOpts({ roughness: 0.62, metalness: 0.06 }), clippingPlanes);
    var blkDarkMat = makeStandardMat('#0B0D10', mOpts({ roughness: 0.88 }), clippingPlanes);
    var blkMidGeo = new THREE.ExtrudeGeometry(hShape, {
      depth: 0.78, bevelEnabled: true, bevelThickness: 0.06, bevelSize: 0.06, bevelSegments: 1
    });
    var blkMid = new THREE.Mesh(blkMidGeo, blkMat);
    blkMid.position.z = zFront + 0.04;
    blkMid.castShadow = !isTrans;
    blkMid.receiveShadow = true;
    root.add(blkMid);

    var blkTopGeo = new THREE.ExtrudeGeometry(hShape, {
      depth: 0.60, bevelEnabled: true, bevelThickness: 0.06, bevelSize: 0.03, bevelSegments: 1
    });
    var blkTop = new THREE.Mesh(blkTopGeo, blkMat);
    blkTop.position.z = zFront + 0.84;
    blkTop.castShadow = !isTrans;
    blkTop.receiveShadow = true;
    root.add(blkTop);

    // Front molded details at z ≈ +0.80
    var zFace = zFront + 1.50;
    var chamber = new THREE.Mesh(new THREE.BoxGeometry(2.15, 1.48, 0.08), blkDarkMat);
    chamber.position.set(-0.08, -0.24, zFace - 0.02);
    root.add(chamber);
    var baffle = boxMesh(1.96, 0.18, 0.10, '#252A32', mOpts({ roughness: 0.6 }), clippingPlanes);
    baffle.rotation.z = 0.44;
    baffle.position.set(-0.08, -0.22, zFace);
    root.add(baffle);

    var ventL = new THREE.Mesh(new THREE.BoxGeometry(0.40, 0.94, 0.06), blkDarkMat);
    ventL.position.set(-1.82, -0.06, zFace - 0.01);
    root.add(ventL);
    var ventR = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.90, 0.06), blkDarkMat);
    ventR.position.set(1.56, -0.90, zFace - 0.01);
    root.add(ventR);

    var lensBoss = cylMesh(0.22, 0.24, 0.08, 16, '#252A32', mOpts({ roughness: 0.52 }), clippingPlanes);
    lensBoss.rotation.x = Math.PI / 2;
    lensBoss.position.set(-0.72, -1.32, zFace + 0.01);
    root.add(lensBoss);
    var lensGlass = cylMesh(0.13, 0.13, 0.09, 16, '#0B0D10', mOpts({ roughness: 0.2, metalness: 0.4 }), clippingPlanes);
    lensGlass.rotation.x = Math.PI / 2;
    lensGlass.position.set(-0.72, -1.32, zFace + 0.02);
    root.add(lensGlass);

    var diam = new THREE.Mesh(new THREE.BoxGeometry(0.48, 0.48, 0.06), blkDarkMat);
    diam.rotation.z = Math.PI / 4;
    diam.position.set(0.04, -1.70, zFace - 0.01);
    root.add(diam);

    var stampMat = makeStandardMat('#ffffff', mOpts({ map: getPpd42StampTexture(), roughness: 0.65 }), clippingPlanes);
    var stampPlate = new THREE.Mesh(new THREE.PlaneGeometry(0.48, 1.06), stampMat);
    stampPlate.position.set(0.88, -1.94, zFace + 0.012);
    root.add(stampPlate);

    // 3. Top-right angled brushed silver metal shield (height 15 mm, protrudes ~6.5 mm above PCB top y=+2.95)
    var sShape = new THREE.Shape();
    sShape.moveTo( 0.99, 3.60);
    sShape.lineTo( 2.02, 3.60);
    sShape.lineTo( 2.31, 3.30);
    sShape.lineTo( 2.31, 2.42);
    sShape.lineTo( 1.43, 1.24);
    sShape.lineTo(-0.04, 0.89);
    sShape.lineTo(-0.10, 1.54);
    sShape.closePath();
    var shieldGeo = new THREE.ExtrudeGeometry(sShape, {
      depth: 1.46, bevelEnabled: true, bevelThickness: 0.03, bevelSize: 0.02, bevelSegments: 1
    });
    var shieldMat = makeStandardMat('#C8CFD6', mOpts({ metalness: 0.78, roughness: 0.28 }), clippingPlanes);
    var shield = new THREE.Mesh(shieldGeo, shieldMat);
    shield.position.z = zFront + 0.01;
    shield.castShadow = !isTrans;
    shield.receiveShadow = true;
    root.add(shield);

    // 4. White 5-pin right-angle shrouded CN1 connector (left edge)
    var cn1Body = boxMesh(0.72, 1.46, 0.72, '#F2F4F7', mOpts({ roughness: 0.45 }), clippingPlanes);
    cn1Body.position.set(-1.78, 1.48, zFront + 0.36);
    root.add(cn1Body);
    var cn1Cav = boxMesh(0.18, 1.24, 0.46, '#2b303a', mOpts({ roughness: 0.85 }), clippingPlanes);
    cn1Cav.position.set(-2.08, 1.48, zFront + 0.36);
    root.add(cn1Cav);
    for (var pi = 0; pi < 5; pi++) {
      var mPin = boxMesh(0.36, 0.064, 0.064, '#d8e0e8', mOpts({ metalness: 0.88, roughness: 0.2 }), clippingPlanes);
      mPin.position.set(-2.14, 1.98 - pi * 0.25, zFront + 0.36);
      root.add(mPin);
    }

    // 5. Two blue square trimmers (VR, height ~5 mm) with yellow + rotors
    [2.08, 1.28].forEach(function (vy) {
      var vr = boxMesh(0.68, 0.68, 0.50, '#1875D1', mOpts({ roughness: 0.42 }), clippingPlanes);
      vr.position.set(-0.74, vy, zFront + 0.25);
      root.add(vr);
      var rotor = cylMesh(0.19, 0.19, 0.06, 16, '#EBD834', mOpts({ roughness: 0.4 }), clippingPlanes);
      rotor.rotation.x = Math.PI / 2;
      rotor.position.set(-0.74, vy, zFront + 0.52);
      root.add(rotor);
      var slot1 = boxMesh(0.24, 0.05, 0.04, '#99820B', mOpts({ roughness: 0.6 }), clippingPlanes);
      slot1.position.set(-0.74, vy, zFront + 0.555);
      root.add(slot1);
      var slot2 = boxMesh(0.05, 0.24, 0.04, '#99820B', mOpts({ roughness: 0.6 }), clippingPlanes);
      slot2.position.set(-0.74, vy, zFront + 0.555);
      root.add(slot2);
    });

    // 6. Dark teal cylindrical electrolytic capacitor (SUNCON 100µF 16V, Ø 6.5 mm × 12 mm)
    var capBodyMat = makeStandardMat('#ffffff', mOpts({ map: getPpd42CapTexture(), roughness: 0.35, metalness: 0.12 }), clippingPlanes);
    var capTopMat = makeStandardMat('#CFD6DD', mOpts({ metalness: 0.85, roughness: 0.22 }), clippingPlanes);
    var capCyl = new THREE.Mesh(new THREE.CylinderGeometry(0.325, 0.325, 1.20, 20), [capBodyMat, capTopMat, capTopMat]);
    capCyl.rotation.x = Math.PI / 2;
    capCyl.position.set(-0.06, 2.40, zFront + 0.60);
    capCyl.castShadow = !isTrans;
    root.add(capCyl);
  }

  var _pmg7FrontTex    = null;

  var _pmg7BackTex     = null;

  var _pmg7AdpFrontTex = null;

  var _pmg7AdpBackTex  = null;

  function getPmg7FrontTexture() {
    if (_pmg7FrontTex) return _pmg7FrontTex;
    var CW = 512, CH = 392;
    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    var grad = ctx.createLinearGradient(0, 0, CW, CH);
    grad.addColorStop(0.0, '#26B8E6');
    grad.addColorStop(0.35, '#0A7BB8');
    grad.addColorStop(0.75, '#076399');
    grad.addColorStop(1.0, '#04416B');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, CW, CH);

    // Subtle brushed highlight streak
    ctx.fillStyle = 'rgba(255,255,255,0.06)';
    ctx.fillRect(0, 28, CW, 42);

    // Bottom-right white barcode sticker
    var sx = 216, sy = 258, sw = 270, sh = 114;
    ctx.fillStyle = '#F2F4F7';
    ctx.strokeStyle = '#CFD6DF';
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(sx + 8, sy); ctx.lineTo(sx + sw - 8, sy); ctx.quadraticCurveTo(sx + sw, sy, sx + sw, sy + 8);
    ctx.lineTo(sx + sw, sy + sh - 8); ctx.quadraticCurveTo(sx + sw, sy + sh, sx + sw - 8, sy + sh);
    ctx.lineTo(sx + 8, sy + sh); ctx.quadraticCurveTo(sx, sy + sh, sx, sy + sh - 8);
    ctx.lineTo(sx, sy + 8); ctx.quadraticCurveTo(sx, sy, sx + 8, sy);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();

    ctx.fillStyle = '#16191e';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.font = '800 20px "Segoe UI", Arial, sans-serif';
    ctx.fillText('PM-G7', sx + 16, sy + 20);

    var barW = [4,3,6,2,3,5,2,4,2,3,7,3,2,5,3,2,4,6,2,3,2,5,2,6,3,4,2,5,2,4,2,3,6,2,4];
    var bx = sx + 16;
    for (var i = 0; i < barW.length && bx < sx + sw - 18; i++) {
      if (i % 2 === 0) ctx.fillRect(bx, sy + 36, barW[i], 46);
      bx += barW[i] + 3;
    }

    ctx.textAlign = 'center';
    ctx.font = 'bold 16px monospace';
    ctx.fillText('G7XBYZYP8EA2400055', sx + sw / 2, sy + 98);

    _pmg7FrontTex = makeSharedCanvasTex(canvas);
    return _pmg7FrontTex;
  }

  function getPmg7BackTexture() {
    if (_pmg7BackTex) return _pmg7BackTex;
    var CW = 512, CH = 392;
    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    var grad = ctx.createLinearGradient(0, 0, CW, CH);
    grad.addColorStop(0.0, '#1FA6D6');
    grad.addColorStop(0.5, '#0973AD');
    grad.addColorStop(1.0, '#043E66');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, CW, CH);

    // Subtle dark recessed mating slot for green adapter (rear view upper-left = front upper-right)
    ctx.fillStyle = '#14181D';
    ctx.fillRect(42, 34, 118, 42);
    ctx.strokeStyle = '#032A45';
    ctx.lineWidth = 3;
    ctx.strokeRect(42, 34, 118, 42);

    _pmg7BackTex = makeSharedCanvasTex(canvas);
    return _pmg7BackTex;
  }

  function getPmg7AdapterFrontTexture() {
    if (_pmg7AdpFrontTex) return _pmg7AdpFrontTex;
    var CW = 256, CH = 242;
    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#1C8247';
    ctx.fillRect(0, 0, CW, CH);

    ctx.strokeStyle = '#279E59';
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(30, 36); ctx.lineTo(30, 86);
    ctx.moveTo(64, 36); ctx.lineTo(64, 86);
    ctx.moveTo(98, 36); ctx.lineTo(98, 86);
    ctx.moveTo(132, 36); ctx.lineTo(132, 86);
    ctx.stroke();

    ctx.fillStyle = '#f8fafc';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '800 18px "Segoe UI", Arial, sans-serif';
    ctx.fillText('P3', 176, 24);

    ctx.font = 'bold 13px "Segoe UI", Arial, sans-serif';
    ctx.fillText('GND', 28, 60);
    ctx.fillText('VCC', 64, 60);
    ctx.fillText('RX',  98, 60);
    ctx.fillText('TX',  132, 60);

    ['VCC','GND','SET','RX','TX','RST'].forEach(function (t, i) {
      ctx.font = 'bold 12px "Segoe UI", Arial, sans-serif';
      ctx.fillText(t, 182, 74 + i * 21);
    });
    ctx.font = '800 18px "Segoe UI", Arial, sans-serif';
    ctx.fillText('P2', 184, 212);

    _pmg7AdpFrontTex = makeSharedCanvasTex(canvas);
    return _pmg7AdpFrontTex;
  }

  function getPmg7AdapterBackTexture() {
    if (_pmg7AdpBackTex) return _pmg7AdpBackTex;
    var CW = 256, CH = 242;
    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#17703D';
    ctx.fillRect(0, 0, CW, CH);

    ctx.strokeStyle = '#248F52';
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(124, 30); ctx.lineTo(124, 120); ctx.lineTo(68, 176);
    ctx.moveTo(158, 30); ctx.lineTo(158, 130); ctx.lineTo(108, 180);
    ctx.moveTo(192, 30); ctx.lineTo(192, 110);
    ctx.moveTo(226, 30); ctx.lineTo(226, 120);
    ctx.stroke();

    // 4 upper solder pads for P3 (mirrored horizontally on rear)
    [124, 158, 192, 226].forEach(function (px) {
      ctx.beginPath();
      ctx.arc(px, 24, 9, 0, Math.PI * 2);
      ctx.fillStyle = '#cfd6de';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(px, 24, 3.6, 0, Math.PI * 2);
      ctx.fillStyle = '#495057';
      ctx.fill();
    });

    // 2 silver via holes
    [[86, 98], [148, 168]].forEach(function (v) {
      ctx.beginPath();
      ctx.arc(v[0], v[1], 7, 0, Math.PI * 2);
      ctx.fillStyle = '#cfd6de';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(v[0], v[1], 2.8, 0, Math.PI * 2);
      ctx.fillStyle = '#0E4D29';
      ctx.fill();
    });

    _pmg7AdpBackTex = makeSharedCanvasTex(canvas);
    return _pmg7AdpBackTex;
  }

  function buildPMG7(item, group, clippingPlanes) {
    var w = Math.max(0.5, Number(item.sx) || 4.7);
    var h = Math.max(0.3, Number(item.sy) || 1.2);
    var d = Math.max(0.5, Number(item.sz) || 3.6);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var W = 4.7, H = 1.2, D = 3.6;
    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    // 1. Two-piece anodized cyan-blue metallic clamshell body (47 × 36 × 12 mm)
    var blueMat = makeStandardMat('#0B7DBB', mOpts({ metalness: 0.72, roughness: 0.28 }), clippingPlanes);
    var blkMat  = makeStandardMat('#14181D', mOpts({ roughness: 0.62, metalness: 0.08 }), clippingPlanes);
    var darkMat = makeStandardMat('#090b0e', mOpts({ roughness: 0.9 }), clippingPlanes);
    var metalMat = makeStandardMat('#d5dce3', mOpts({ metalness: 0.88, roughness: 0.22 }), clippingPlanes);

    var upperHalf = new THREE.Mesh(new THREE.BoxGeometry(W - 0.16, 0.56, D), blueMat);
    upperHalf.position.y = 0.30;
    upperHalf.castShadow = !isTrans;
    upperHalf.receiveShadow = true;
    root.add(upperHalf);

    var lowerHalf = new THREE.Mesh(new THREE.BoxGeometry(W - 0.16, 0.56, D), blueMat);
    lowerHalf.position.y = -0.30;
    lowerHalf.castShadow = !isTrans;
    lowerHalf.receiveShadow = true;
    root.add(lowerHalf);

    // Crisp dark horizontal center seam groove between upper & lower clamshell
    var seam = new THREE.Mesh(new THREE.BoxGeometry(W - 0.14, 0.05, D + 0.015), darkMat);
    root.add(seam);

    // Front (+Y) barcode texture & rear (-Y) clean anodized metal plate
    var fPlate = new THREE.Mesh(
      new THREE.PlaneGeometry(W - 0.16, D),
      makeStandardMat('#ffffff', mOpts({ map: getPmg7FrontTexture(), metalness: 0.32, roughness: 0.36 }), clippingPlanes)
    );
    fPlate.rotation.x = -Math.PI / 2;
    fPlate.position.y = 0.585;
    root.add(fPlate);

    var bPlate = new THREE.Mesh(
      new THREE.PlaneGeometry(W - 0.16, D),
      makeStandardMat('#ffffff', mOpts({ map: getPmg7BackTexture(), metalness: 0.55, roughness: 0.32 }), clippingPlanes)
    );
    bPlate.rotation.x = Math.PI / 2;
    bPlate.position.y = -0.585;
    root.add(bPlate);

    // Thin black plastic side end caps (~1.2 mm thick) on left (-X) and right (+X)
    var capL = new THREE.Mesh(new THREE.BoxGeometry(0.12, H - 0.04, D), blkMat);
    capL.position.x = -W / 2 + 0.06;
    capL.castShadow = !isTrans;
    root.add(capL);
    var capR = new THREE.Mesh(new THREE.BoxGeometry(0.12, H - 0.04, D), blkMat);
    capR.position.x = W / 2 - 0.06;
    capR.castShadow = !isTrans;
    root.add(capR);

    // 4 symmetric small black square locking recesses on back long +Z side
    [-1.68, 1.68].forEach(function (lx) {
      [-0.24, 0.24].forEach(function (ly) {
        var notch = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.18, 0.04), darkMat);
        notch.position.set(lx, ly, D / 2 + 0.01);
        root.add(notch);
      });
    });

    // Real-photo asymmetric square locking recesses on front/jumper -Z side
    [
      [ 2.06,  0.13, 0.15, 0.15], // upper-left (below slim slot left edge)
      [-2.02,  0.25, 0.16, 0.16], // upper-right (right of fan opening)
      [ 0.10, -0.22, 0.16, 0.16], // lower-center
      [-2.02, -0.19, 0.16, 0.16]  // lower-right (aligned below upper-right)
    ].forEach(function (n) {
      var fn = new THREE.Mesh(new THREE.BoxGeometry(n[2], n[3], 0.02), darkMat);
      fn.position.set(n[0], n[1], -D / 2 - 0.008);
      root.add(fn);
    });

    // Air intake/exhaust holes on the -Z blue metallic face (same face as green adapter P3 jumper pins)
    function makeStadiumShape(sw, sh) {
      var r = sh / 2;
      var hw = Math.max(0, sw / 2 - r);
      var s = new THREE.Shape();
      s.moveTo(-hw, -r);
      s.lineTo(hw, -r);
      s.absarc(hw, 0, r, -Math.PI / 2, Math.PI / 2, false);
      s.lineTo(-hw, r);
      s.absarc(-hw, 0, r, Math.PI / 2, Math.PI * 1.5, false);
      return s;
    }

    var rimMat    = makeStandardMat('#042a40', mOpts({ metalness: 0.45, roughness: 0.45 }), clippingPlanes);
    var cavMat    = makeStandardMat('#050709', mOpts({ roughness: 0.95, metalness: 0.0 }), clippingPlanes);
    var baffleMat = makeStandardMat('#1d242c', mOpts({ roughness: 0.65, metalness: 0.12 }), clippingPlanes);
    var vaneMat   = makeStandardMat('#1d232b', mOpts({ roughness: 0.55, metalness: 0.15 }), clippingPlanes);

    // Left slim rounded horizontal slot (upper-left, directly above P3 jumper wire area)
    var slotRim = new THREE.Mesh(new THREE.ShapeGeometry(makeStadiumShape(1.09, 0.23), 12), rimMat);
    slotRim.rotation.y = Math.PI;
    slotRim.position.set(1.38, 0.30, -D / 2 - 0.004);
    root.add(slotRim);

    var slotCav = new THREE.Mesh(new THREE.ShapeGeometry(makeStadiumShape(1.03, 0.17), 12), cavMat);
    slotCav.rotation.y = Math.PI;
    slotCav.position.set(1.38, 0.30, -D / 2 - 0.009);
    root.add(slotCav);

    var slotBaffle = new THREE.Mesh(new THREE.BoxGeometry(0.76, 0.032, 0.012), baffleMat);
    slotBaffle.position.set(1.38, 0.30, -D / 2 - 0.010);
    root.add(slotBaffle);

    // Right larger rectangular micro-fan opening (upper-right) with 3 angled internal impeller vanes
    var fanRim = new THREE.Mesh(new THREE.BoxGeometry(1.06, 0.43, 0.012), rimMat);
    fanRim.position.set(-1.27, 0.31, -D / 2 - 0.004);
    root.add(fanRim);

    var fanCav = new THREE.Mesh(new THREE.BoxGeometry(1.00, 0.38, 0.016), cavMat);
    fanCav.position.set(-1.27, 0.31, -D / 2 - 0.008);
    root.add(fanCav);

    [-1.52, -1.27, -1.02].forEach(function (vx) {
      var vane = new THREE.Mesh(new THREE.BoxGeometry(0.10, 0.34, 0.014), vaneMat);
      vane.position.set(vx, 0.31, -D / 2 - 0.012);
      vane.rotation.y = 0.28;
      vane.rotation.z = 0.08;
      root.add(vane);
    });

    // 2. Green adapter PCB (19 × 18 × 1.6 mm) mounted at rear top-right
    // Protrudes ~6.8 mm past -Z (-1.80 -> -2.48) and ~7.5 mm past +X (+2.35 -> +3.10)
    var adpW = 1.90, adpT = 0.16, adpD = 1.80;
    var adpCx = 2.15, adpCy = -0.44, adpCz = -1.58;
    var adpSlab = boxMesh(adpW, adpT, adpD, '#1C8247', mOpts({ roughness: 0.45, metalness: 0.08 }), clippingPlanes);
    adpSlab.position.set(adpCx, adpCy, adpCz);
    root.add(adpSlab);

    var adpTop = new THREE.Mesh(
      new THREE.PlaneGeometry(adpW, adpD),
      makeStandardMat('#ffffff', mOpts({ map: getPmg7AdapterFrontTexture(), roughness: 0.4 }), clippingPlanes)
    );
    adpTop.rotation.x = -Math.PI / 2;
    adpTop.position.set(adpCx, adpCy + adpT / 2 + 0.004, adpCz);
    root.add(adpTop);

    var adpBot = new THREE.Mesh(
      new THREE.PlaneGeometry(adpW, adpD),
      makeStandardMat('#ffffff', mOpts({ map: getPmg7AdapterBackTexture(), roughness: 0.46 }), clippingPlanes)
    );
    adpBot.rotation.x = Math.PI / 2;
    adpBot.position.set(adpCx, adpCy - adpT / 2 - 0.004, adpCz);
    root.add(adpBot);

    // Small black mating bridge connecting adapter to blue body rear slot
    var bridge = boxMesh(0.95, 0.24, 0.36, '#1b1f24', mOpts({ roughness: 0.56 }), clippingPlanes);
    bridge.position.set(1.68, adpCy + 0.16, -1.48);
    root.add(bridge);

    // Top P3 1×4 straight male header (silver pins extending ~8.5 mm along -Z)
    var p3Base = boxMesh(1.02, 0.25, 0.25, '#1b1f24', mOpts({ roughness: 0.56 }), clippingPlanes);
    p3Base.position.set(1.78, adpCy + adpT / 2 + 0.125, -2.35);
    root.add(p3Base);
    for (var p3i = 0; p3i < 4; p3i++) {
      var p3x = 1.78 - 1.5 * 0.254 + p3i * 0.254;
      var p3Pin = new THREE.Mesh(new THREE.BoxGeometry(0.064, 0.064, 0.85), metalMat);
      p3Pin.position.set(p3x, adpCy + adpT / 2 + 0.125, -2.90);
      root.add(p3Pin);
    }

    // Right P2 white SMD shrouded socket + 8 tiny silver SMD leads along -X
    var p2Sock = boxMesh(0.28, 0.32, 1.18, '#F1F3F6', mOpts({ roughness: 0.45 }), clippingPlanes);
    p2Sock.position.set(adpCx + adpW / 2 - 0.16, adpCy + adpT / 2 + 0.16, adpCz + 0.08);
    root.add(p2Sock);
    var p2Cav = boxMesh(0.08, 0.18, 1.00, '#2b303a', mOpts({ roughness: 0.85 }), clippingPlanes);
    p2Cav.position.set(adpCx + adpW / 2 - 0.02, adpCy + adpT / 2 + 0.16, adpCz + 0.08);
    root.add(p2Cav);
    for (var si = 0; si < 8; si++) {
      var leg = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.04, 0.055), metalMat);
      leg.position.set(adpCx + adpW / 2 - 0.34, adpCy + adpT / 2 + 0.02, adpCz - 0.36 + si * 0.125);
      root.add(leg);
    }
  }

  function drawSilverRingCanvas(ctx, cx, cy, outerR, innerR) {
    ctx.beginPath();
    ctx.arc(cx, cy, outerR, 0, Math.PI * 2);
    ctx.fillStyle = '#C8CFD8';
    ctx.fill();
    ctx.strokeStyle = '#8F99A6';
    ctx.lineWidth = 2.5;
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(cx, cy, innerR, 0, Math.PI * 2);
    ctx.fillStyle = '#07080a';
    ctx.fill();
  }

  function drawGearOutlineCanvas(ctx, cx, cy, rOuter, rInner, teeth, openTop) {
    ctx.save();
    ctx.beginPath();
    var step = (Math.PI * 2) / teeth;
    var started = false;
    for (var i = 0; i < teeth; i++) {
      var a0 = i * step - Math.PI / 2;
      var a1 = a0 + step * 0.22;
      var a2 = a0 + step * 0.30;
      var a3 = a0 + step * 0.70;
      var a4 = a0 + step * 0.78;
      // Leave top tooth gap open when openTop === true
      if (openTop && i === 0) { started = false; continue; }
      if (openTop && i === teeth - 1) {
        var pe = [cx + Math.cos(a1) * rInner, cy + Math.sin(a1) * rInner];
        if (started) ctx.lineTo(pe[0], pe[1]);
        break;
      }
      var p0 = [cx + Math.cos(a0) * rInner, cy + Math.sin(a0) * rInner];
      if (!started) { ctx.moveTo(p0[0], p0[1]); started = true; }
      else { ctx.lineTo(p0[0], p0[1]); }
      ctx.lineTo(cx + Math.cos(a1) * rInner, cy + Math.sin(a1) * rInner);
      ctx.lineTo(cx + Math.cos(a2) * rOuter, cy + Math.sin(a2) * rOuter);
      ctx.lineTo(cx + Math.cos(a3) * rOuter, cy + Math.sin(a3) * rOuter);
      ctx.lineTo(cx + Math.cos(a4) * rInner, cy + Math.sin(a4) * rInner);
    }
    if (!openTop) ctx.closePath();
    ctx.stroke();
    ctx.restore();
  }

  var _rgbLedFrontTex = null;

  var _rgbLedBackTex  = null;

  var _res221Tex      = null;

  function drawYurobotLogoCanvas(ctx, ox, oy) {
    ctx.save();
    ctx.translate(ox, oy);
    ctx.strokeStyle = '#eef2f6';
    ctx.fillStyle = '#eef2f6';
    ctx.lineWidth = 6.2;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    // Y
    ctx.beginPath();
    ctx.moveTo(0, 0); ctx.lineTo(13, 21); ctx.lineTo(26, 0);
    ctx.moveTo(13, 21); ctx.lineTo(13, 40);
    ctx.stroke();
    // U
    ctx.beginPath();
    ctx.moveTo(39, 0); ctx.lineTo(39, 31); ctx.quadraticCurveTo(39, 40, 48, 40);
    ctx.lineTo(56, 40); ctx.quadraticCurveTo(65, 40, 65, 31); ctx.lineTo(65, 0);
    ctx.stroke();
    // R
    ctx.beginPath();
    ctx.moveTo(79, 40); ctx.lineTo(79, 0); ctx.lineTo(95, 0);
    ctx.quadraticCurveTo(104, 0, 104, 10); ctx.quadraticCurveTo(104, 21, 95, 21);
    ctx.lineTo(79, 21); ctx.moveTo(92, 21); ctx.lineTo(104, 40);
    ctx.stroke();
    // O (robot face)
    ctx.beginPath();
    ctx.moveTo(128, 0); ctx.lineTo(136, 0); ctx.quadraticCurveTo(146, 0, 146, 12);
    ctx.lineTo(146, 28); ctx.quadraticCurveTo(146, 40, 136, 40);
    ctx.lineTo(128, 40); ctx.quadraticCurveTo(118, 40, 118, 28);
    ctx.lineTo(118, 12); ctx.quadraticCurveTo(118, 0, 128, 0);
    ctx.closePath();
    ctx.stroke();
    ctx.beginPath(); ctx.arc(127, 15, 3.2, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(137, 15, 3.2, 0, Math.PI * 2); ctx.fill();
    ctx.lineWidth = 3.8;
    ctx.beginPath(); ctx.arc(132, 24, 6.5, 0.25, Math.PI - 0.25); ctx.stroke();
    // B
    ctx.lineWidth = 6.2;
    ctx.beginPath();
    ctx.moveTo(160, 40); ctx.lineTo(160, 0); ctx.lineTo(176, 0);
    ctx.quadraticCurveTo(185, 0, 185, 10); ctx.quadraticCurveTo(185, 19, 175, 20);
    ctx.lineTo(160, 20);
    ctx.moveTo(175, 20); ctx.quadraticCurveTo(187, 21, 187, 30);
    ctx.quadraticCurveTo(187, 40, 176, 40); ctx.lineTo(160, 40);
    ctx.stroke();
    // O
    ctx.beginPath();
    ctx.moveTo(211, 0); ctx.lineTo(218, 0); ctx.quadraticCurveTo(228, 0, 228, 12);
    ctx.lineTo(228, 28); ctx.quadraticCurveTo(228, 40, 218, 40);
    ctx.lineTo(211, 40); ctx.quadraticCurveTo(201, 40, 201, 28);
    ctx.lineTo(201, 12); ctx.quadraticCurveTo(201, 0, 211, 0);
    ctx.closePath();
    ctx.stroke();
    // T
    ctx.beginPath();
    ctx.moveTo(238, 0); ctx.lineTo(264, 0);
    ctx.moveTo(251, 0); ctx.lineTo(251, 40);
    ctx.stroke();
    ctx.restore();
  }

  function getRes221Texture() {
    if (_res221Tex) return _res221Tex;
    var CW = 128, CH = 64;
    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');
    ctx.fillStyle = '#171b21';
    ctx.fillRect(0, 0, CW, CH);
    ctx.fillStyle = '#eef2f6';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '800 38px monospace';
    ctx.fillText('221', CW / 2, CH / 2 + 2);
    _res221Tex = makeSharedCanvasTex(canvas);
    return _res221Tex;
  }

  function getRgbLedFrontTexture() {
    if (_rgbLedFrontTex) return _rgbLedFrontTex;
    var CW = 512, CH = 426;
    var W = 2.4, D = 2.0;
    var toX = function (x) { return ((x + W / 2) / W) * CW; };
    var toY = function (z) { return ((z + D / 2) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#14161A';
    ctx.fillRect(0, 0, CW, CH);

    // Horizontal dark-gray copper traces (V direct to LED; R/G/B via 221 resistor pads)
    ctx.strokeStyle = '#2d333e';
    ctx.lineWidth = 6;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(toX(-0.22), toY(-0.27)); ctx.lineTo(toX(0.02), toY(-0.381)); ctx.lineTo(toX(0.96), toY(-0.381));
    ctx.moveTo(toX(-0.18), toY(-0.127)); ctx.lineTo(toX(0.96), toY(-0.127));
    ctx.moveTo(toX(-0.18), toY( 0.127)); ctx.lineTo(toX(0.96), toY( 0.127));
    ctx.moveTo(toX(-0.22), toY( 0.27)); ctx.lineTo(toX(0.02), toY( 0.381)); ctx.lineTo(toX(0.96), toY( 0.381));
    ctx.stroke();

    // Two smooth silver M3 mounting rings (identical to BH1750)
    drawSilverRingCanvas(ctx, toX(0.65), toY(-0.72), toS(0.195), toS(0.155));
    drawSilverRingCanvas(ctx, toX(0.65), toY( 0.72), toS(0.195), toS(0.155));

    // Left-top white silhouette LED icon (pointing left: 3 rays + dome + flange + 2 legs)
    ctx.save();
    ctx.fillStyle = '#eef2f6';
    ctx.strokeStyle = '#eef2f6';
    ctx.lineWidth = 4.5;
    ctx.lineCap = 'round';
    var ix = toX(-0.78), iy = toY(-0.68);
    ctx.beginPath();
    ctx.moveTo(ix - 54, iy);      ctx.lineTo(ix - 41, iy);
    ctx.moveTo(ix - 48, iy - 19); ctx.lineTo(ix - 37, iy - 12);
    ctx.moveTo(ix - 48, iy + 19); ctx.lineTo(ix - 37, iy + 12);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(ix - 14, iy, 17, Math.PI * 0.5, Math.PI * 1.5, false);
    ctx.lineTo(ix + 12, iy - 17);
    ctx.lineTo(ix + 12, iy + 17);
    ctx.closePath();
    ctx.fill();
    ctx.fillRect(ix + 12, iy - 21, 7, 42);
    ctx.beginPath();
    ctx.moveTo(ix + 19, iy - 8); ctx.lineTo(ix + 48, iy - 8);
    ctx.moveTo(ix + 19, iy + 8); ctx.lineTo(ix + 42, iy + 8);
    ctx.stroke();
    ctx.restore();

    // Top-center bold white title LED-RGB
    ctx.fillStyle = '#eef2f6';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '800 32px "Segoe UI", Arial, sans-serif';
    ctx.fillText('LED-RGB', toX(-0.02), toY(-0.68));

    // Bottom YUROBOT logo (identical to BH1750)
    drawYurobotLogoCanvas(ctx, toX(-0.92), toY(0.66));

    // Right pin labels top → bottom: V · R · G · B + vertical white divider segments
    ctx.fillStyle = '#eef2f6';
    ctx.strokeStyle = '#eef2f6';
    ctx.lineWidth = 3.5;
    ctx.textAlign = 'right';
    ctx.textBaseline = 'middle';
    ctx.font = '800 26px "Segoe UI", Arial, sans-serif';
    [
      ['V', -0.381],
      ['R', -0.127],
      ['G',  0.127],
      ['B',  0.381]
    ].forEach(function (item) {
      var py = toY(item[1]);
      ctx.fillText(item[0], toX(0.82), py);
      ctx.beginPath();
      ctx.moveTo(toX(0.88), py - 14);
      ctx.lineTo(toX(0.88), py + 14);
      ctx.stroke();
    });

    _rgbLedFrontTex = makeSharedCanvasTex(canvas);
    return _rgbLedFrontTex;
  }

  function getRgbLedBackTexture() {
    if (_rgbLedBackTex) return _rgbLedBackTex;
    var CW = 512, CH = 426;
    var W = 2.4, D = 2.0;
    // Flip top-to-bottom so +X header stays right, front -Z (V) moves to bottommost square pad
    var toX = function (x) { return ((x + W / 2) / W) * CW; };
    var toY = function (z) { return ((D / 2 - z) / D) * CH; };
    var toS = function (s) { return (s / W) * CW; };

    var canvas = document.createElement('canvas');
    canvas.width = CW;
    canvas.height = CH;
    var ctx = canvas.getContext('2d');

    ctx.fillStyle = '#14161A';
    ctx.fillRect(0, 0, CW, CH);

    // 2 smooth silver M3 mounting rings
    drawSilverRingCanvas(ctx, toX(0.65), toY( 0.72), toS(0.195), toS(0.155));
    drawSilverRingCanvas(ctx, toX(0.65), toY(-0.72), toS(0.195), toS(0.155));

    // Top left~center 2 white gear icons (identical to BH1750)
    ctx.save();
    ctx.strokeStyle = '#eef2f6';
    ctx.fillStyle = '#eef2f6';
    ctx.lineWidth = 6.5;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    var g1x = CW * 0.21, g1y = CH * 0.17;
    drawGearOutlineCanvas(ctx, g1x, g1y, 38, 28, 8, true);
    ctx.beginPath(); ctx.arc(g1x, g1y, 14, 0, Math.PI * 2); ctx.stroke();

    var g2x = CW * 0.43, g2y = CH * 0.17;
    drawGearOutlineCanvas(ctx, g2x, g2y, 38, 28, 8, false);
    ctx.beginPath();
    ctx.moveTo(g2x, g2y - 15);
    ctx.bezierCurveTo(g2x + 14, g2y - 10, g2x + 15, g2y + 7, g2x, g2y + 18);
    ctx.bezierCurveTo(g2x - 15, g2y + 7, g2x - 14, g2y - 10, g2x, g2y - 15);
    ctx.closePath();
    ctx.fill();
    ctx.restore();

    // Center-left: 4 vertical silver circular through-hole pads for the RGB LED legs
    [-0.27, -0.09, 0.09, 0.27].forEach(function (lz) {
      var lx = toX(-0.50), ly = toY(lz);
      ctx.beginPath();
      ctx.arc(lx, ly, 16, 0, Math.PI * 2);
      ctx.fillStyle = '#C8CFD8';
      ctx.fill();
      ctx.strokeStyle = '#8F99A6';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(lx, ly, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = '#495057';
      ctx.fill();
    });

    // Right 4 header solder pads (top 3 circular for B/G/R, bottommost 1 square pad for V Pin 1)
    [0.381, 0.127, -0.127].forEach(function (pz) {
      var px = toX(1.06), py = toY(pz);
      ctx.beginPath();
      ctx.arc(px, py, 19, 0, Math.PI * 2);
      ctx.fillStyle = '#C8CFD8';
      ctx.fill();
      ctx.strokeStyle = '#8F99A6';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(px, py, 6.5, 0, Math.PI * 2);
      ctx.fillStyle = '#495057';
      ctx.fill();
    });
    var sqX = toX(1.06), sqY = toY(-0.381);
    ctx.fillStyle = '#C8CFD8';
    ctx.strokeStyle = '#8F99A6';
    ctx.lineWidth = 2;
    ctx.fillRect(sqX - 18, sqY - 18, 36, 36);
    ctx.strokeRect(sqX - 18, sqY - 18, 36, 36);
    ctx.beginPath();
    ctx.arc(sqX, sqY, 6.5, 0, Math.PI * 2);
    ctx.fillStyle = '#495057';
    ctx.fill();

    _rgbLedBackTex = makeSharedCanvasTex(canvas);
    return _rgbLedBackTex;
  }

  function buildRgbLed(item, group, clippingPlanes) {
    var w = Math.max(0.5, Number(item.sx) || 2.4);
    var h = Math.max(0.3, Number(item.sy) || 1.26);
    var d = Math.max(0.5, Number(item.sz) || 2.0);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var W = 2.4, D = 2.0, H = 1.26, pcbT = 0.16;
    var yBot = -0.63;
    var yTop = yBot + pcbT; // -0.47; LED top reaches yTop + 1.10 = +0.63
    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    // 1. Rounded jet-black PCB (24 × 20 × 1.6 mm, r = 2.5 mm) with 2 M3 silver holes
    var hw = W / 2, hd = D / 2, cr = 0.25;
    var shape = new THREE.Shape();
    shape.moveTo(-hw + cr, -hd);
    shape.lineTo( hw - cr, -hd);
    shape.absarc( hw - cr, -hd + cr, cr, -Math.PI / 2, 0, false);
    shape.lineTo( hw, hd - cr);
    shape.absarc( hw - cr,  hd - cr, cr, 0, Math.PI / 2, false);
    shape.lineTo(-hw + cr,  hd);
    shape.absarc(-hw + cr,  hd - cr, cr, Math.PI / 2, Math.PI, false);
    shape.lineTo(-hw, -hd + cr);
    shape.absarc(-hw + cr, -hd + cr, cr, Math.PI, Math.PI * 1.5, false);

    [[0.65, -0.72], [0.65, 0.72]].forEach(function (hp) {
      var p = new THREE.Path();
      p.absarc(hp[0], -hp[1], 0.155, 0, Math.PI * 2, true);
      shape.holes.push(p);
    });

    var pcbGeo = new THREE.ExtrudeGeometry(shape, { depth: pcbT, bevelEnabled: false, curveSegments: 14 });
    pcbGeo.rotateX(-Math.PI / 2);
    var pcbMesh = new THREE.Mesh(pcbGeo, makeStandardMat('#14161A', mOpts({ roughness: 0.34, metalness: 0.08 }), clippingPlanes));
    pcbMesh.position.y = yBot;
    pcbMesh.castShadow = !isTrans;
    pcbMesh.receiveShadow = true;
    root.add(pcbMesh);

    // Front UV cap (+Y)
    var topGeo = new THREE.ShapeGeometry(shape, 14);
    var tPos = topGeo.attributes.position, tUv = topGeo.attributes.uv;
    for (var ti = 0; ti < tPos.count; ti++) {
      tUv.setXY(ti, (tPos.getX(ti) + hw) / W, (tPos.getY(ti) + hd) / D);
    }
    tUv.needsUpdate = true;
    topGeo.rotateX(-Math.PI / 2);
    var topCap = new THREE.Mesh(topGeo, makeStandardMat('#ffffff', mOpts({
      map: getRgbLedFrontTexture(), roughness: 0.32, metalness: 0.08
    }), clippingPlanes));
    topCap.position.y = yTop + 0.004;
    root.add(topCap);

    // Rear UV cap (-Y, flipped winding, top-to-bottom UV)
    var botGeo = new THREE.ShapeGeometry(shape, 14);
    var bPos = botGeo.attributes.position, bUv = botGeo.attributes.uv;
    for (var bi = 0; bi < bPos.count; bi++) {
      bUv.setXY(bi, (bPos.getX(bi) + hw) / W, (hd - bPos.getY(bi)) / D);
    }
    bUv.needsUpdate = true;
    botGeo.rotateX(-Math.PI / 2);
    if (botGeo.index) {
      var idx = botGeo.index.array;
      for (var ii = 0; ii < idx.length; ii += 3) {
        var tmp = idx[ii + 1]; idx[ii + 1] = idx[ii + 2]; idx[ii + 2] = tmp;
      }
      botGeo.index.needsUpdate = true;
    }
    botGeo.computeVertexNormals();
    var botCap = new THREE.Mesh(botGeo, makeStandardMat('#ffffff', mOpts({
      map: getRgbLedBackTexture(), roughness: 0.28, metalness: 0.08
    }), clippingPlanes));
    botCap.position.y = yBot - 0.004;
    root.add(botCap);

    var silverRingMat = makeStandardMat('#C8CFD8', mOpts({ metalness: 0.80, roughness: 0.26, side: THREE.DoubleSide }), clippingPlanes);
    [[0.65, -0.72], [0.65, 0.72]].forEach(function (hp) {
      var r = new THREE.Mesh(new THREE.CylinderGeometry(0.157, 0.157, pcbT + 0.008, 16, 1, true), silverRingMat);
      r.position.set(hp[0], yBot + pcbT / 2, hp[1]);
      root.add(r);
    });

    var metalMat = makeStandardMat('#d5dce3', mOpts({ metalness: 0.86, roughness: 0.22 }), clippingPlanes);
    var goldPinMat = makeStandardMat('#D4BE7A', mOpts({ metalness: 0.88, roughness: 0.22 }), clippingPlanes);

    // 2. Internal metallic lead frame inside LED (faintly visible through frosted epoxy shell)
    var ledX = -0.50, ledZ = 0.0;
    [-0.27, -0.09, 0.09, 0.27].forEach(function (lz) {
      var lead = new THREE.Mesh(new THREE.BoxGeometry(0.032, 0.44, 0.032), metalMat);
      lead.position.set(ledX, yTop + 0.24, lz);
      root.add(lead);
      // Shiny silver solder dome on rear (-Y) for each of the 4 LED legs
      var ledBall = new THREE.Mesh(new THREE.SphereGeometry(0.056, 12, 8), metalMat);
      ledBall.scale.set(1, 0.65, 1);
      ledBall.position.set(ledX, yBot - 0.018, lz);
      root.add(ledBall);
    });
    var cup = boxMesh(0.16, 0.12, 0.26, '#cfd6de', mOpts({ metalness: 0.85, roughness: 0.2 }), clippingPlanes);
    cup.position.set(ledX, yTop + 0.44, ledZ);
    root.add(cup);

    // 3. Milky-white diffused 8 mm bullet RGB LED (total height 11 mm above yTop)
    var ledShellMat = makeStandardMat('#f0f4f8', {
      transparent: true,
      opacity: isTrans ? Math.min(0.84, op * 0.84) : 0.84,
      roughness: 0.45,
      metalness: 0.04
    }, clippingPlanes);
    // Lower flange (Ø 9.2 mm × 1.0 mm)
    var flange = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.46, 0.10, 28), ledShellMat);
    flange.position.set(ledX, yTop + 0.05, ledZ);
    flange.castShadow = !isTrans;
    flange.receiveShadow = true;
    root.add(flange);
    // Main cylinder (Ø 8.0 mm × 6.0 mm)
    var barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.40, 0.40, 0.60, 28), ledShellMat);
    barrel.position.set(ledX, yTop + 0.40, ledZ);
    barrel.castShadow = !isTrans;
    barrel.receiveShadow = true;
    root.add(barrel);
    // Hemispherical top dome (r = 4.0 mm, apex at yTop + 1.10)
    var domeMesh = new THREE.Mesh(new THREE.SphereGeometry(0.40, 28, 16, 0, Math.PI * 2, 0, Math.PI / 2), ledShellMat);
    domeMesh.position.set(ledX, yTop + 0.70, ledZ);
    domeMesh.castShadow = !isTrans;
    root.add(domeMesh);

    // 4. Three horizontal black SMD 221 (220 Ω) resistors on R, G, B lines ONLY (V is direct!)
    var resSideMat = makeStandardMat('#171b21', mOpts({ roughness: 0.52 }), clippingPlanes);
    var resTopMat  = makeStandardMat('#ffffff', mOpts({ map: getRes221Texture(), roughness: 0.48 }), clippingPlanes);
    var resMats = [resSideMat, resSideMat, resTopMat, resSideMat, resSideMat, resSideMat];
    [-0.127, 0.127, 0.381].forEach(function (rz) {
      var body = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.055, 0.14), resMats);
      body.position.set(0.22, yTop + 0.028, rz);
      root.add(body);
      [-0.125, 0.125].forEach(function (ox) {
        var term = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.058, 0.145), metalMat);
        term.position.set(0.22 + ox, yTop + 0.029, rz);
        root.add(term);
      });
    });

    // 5. Right 4-pin 90° right-angle male header (V · R · G · B)
    var hdrBase = boxMesh(0.25, 0.25, 1.02, '#1c2026', mOpts({ roughness: 0.56 }), clippingPlanes);
    hdrBase.position.set(1.06, yTop + 0.125, 0);
    root.add(hdrBase);
    [-0.381, -0.127, 0.127, 0.381].forEach(function (pz) {
      // Vertical through-hole pin leg bending 90° into horizontal pin
      var vLeg = new THREE.Mesh(new THREE.BoxGeometry(0.064, 0.34, 0.064), goldPinMat);
      vLeg.position.set(1.06, yBot + 0.15, pz);
      root.add(vLeg);
      // Horizontal protruding pin (~8.6 mm past PCB edge +1.20 to +2.06)
      var hPin = new THREE.Mesh(new THREE.BoxGeometry(1.00, 0.064, 0.064), goldPinMat);
      hPin.position.set(1.56, yTop + 0.125, pz);
      root.add(hPin);
      // Subtle through-hole solder dome on rear (-Y) keeping bottommost square V pad clear
      var dome = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.046, 0.028, 12), metalMat);
      dome.position.set(1.06, yBot - 0.014, pz);
      root.add(dome);
    });
  }

  var _lcd1602Tex = null;

  function getLcd1602ScreenTexture() {
    if (_lcd1602Tex) return _lcd1602Tex;
    var canvas = document.createElement('canvas');
    canvas.width = 512;
    canvas.height = 160;
    var ctx = canvas.getContext('2d');
    // Blue backlit HD44780 LCD background
    var grad = ctx.createLinearGradient(0, 0, 0, 160);
    grad.addColorStop(0, '#0b5fd1');
    grad.addColorStop(0.5, '#1372eb');
    grad.addColorStop(1, '#094db0');
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 512, 160);
    // Faint 16x2 character cells
    ctx.fillStyle = 'rgba(255,255,255,0.08)';
    for (var r = 0; r < 2; r++) {
      for (var c = 0; c < 16; c++) {
        ctx.fillRect(16 + c * 30, 18 + r * 68, 24, 54);
      }
    }
    ctx.fillStyle = '#e8f5ff';
    ctx.font = 'bold 42px monospace';
    ctx.textBaseline = 'middle';
    ctx.fillText('READY', 22, 46);
    ctx.font = 'bold 34px monospace';
    ctx.fillStyle = '#d0ebff';
    ctx.fillText('TAP CARD', 22, 114);
    _lcd1602Tex = makeSharedCanvasTex(canvas);
    return _lcd1602Tex;
  }

  function buildAHT20BMP280(item, group, clippingPlanes) {
    var w = item.sx || 2.0, h = item.sy || 0.45, d = item.sz || 1.6;
    var pcbT = h * 0.36;
    var pcb = boxMesh(w, pcbT, d, '#4c2a85', { roughness: 0.42 }, clippingPlanes);
    pcb.position.y = -h * 0.15;
    group.add(pcb);
    addEdges(group, pcb.geometry, '#2e1654', 0.5, 25, clippingPlanes);
    // Mounting holes (gold rings)
    [-0.36, 0.36].forEach(function (fx) {
      var ring = cylMesh(0.16, 0.16, pcbT + 0.02, 14, '#d9b44a', { metalness: 0.75, roughness: 0.25 }, clippingPlanes);
      ring.position.set(w * fx, -h * 0.15, -d * 0.3);
      group.add(ring);
    });
    // White square AHT20 sensor package with dark sensor window
    var aht = boxMesh(0.55, 0.14, 0.55, '#f1f3f5', { roughness: 0.55 }, clippingPlanes);
    aht.position.set(-w * 0.18, pcbT * 0.5 - h * 0.15 + 0.07, -d * 0.02);
    group.add(aht);
    var ahtWin = boxMesh(0.24, 0.03, 0.24, '#212529', { roughness: 0.6 }, clippingPlanes);
    ahtWin.position.set(-w * 0.18, pcbT * 0.5 - h * 0.15 + 0.145, -d * 0.02);
    group.add(ahtWin);
    // Silver metal BMP280 barometer can
    var bmp = boxMesh(0.32, 0.12, 0.26, '#c8d0d8', { metalness: 0.85, roughness: 0.22 }, clippingPlanes);
    bmp.position.set(w * 0.22, pcbT * 0.5 - h * 0.15 + 0.06, -d * 0.05);
    group.add(bmp);
    var bmpHole = cylMesh(0.04, 0.04, 0.03, 10, '#111418', {}, clippingPlanes);
    bmpHole.position.set(w * 0.22, pcbT * 0.5 - h * 0.15 + 0.125, -d * 0.05);
    group.add(bmpHole);
    // 4-pin header along front edge (VIN, GND, SCL, SDA)
    var hdr = boxMesh(w * 0.56, 0.16, 0.22, '#1d2127', { roughness: 0.5 }, clippingPlanes);
    hdr.position.set(0, pcbT * 0.5 - h * 0.15 + 0.08, d * 0.36);
    group.add(hdr);
    for (var i = 0; i < 4; i++) {
      var pin = boxMesh(0.05, 0.32, 0.05, '#e2c15d', { metalness: 0.85, roughness: 0.25 }, clippingPlanes);
      pin.position.set(-w * 0.18 + i * (w * 0.12), pcbT * 0.5 - h * 0.15 + 0.18, d * 0.36);
      group.add(pin);
    }
  }

  function buildIMX477HQCam(item, group, clippingPlanes) {
    var w = item.sx || 3.8, h = item.sy || 3.8, d = item.sz || 4.2;
    var pcb = boxMesh(w, h, 0.28, '#1f5132', { roughness: 0.42 }, clippingPlanes);
    pcb.position.z = -d * 0.38;
    group.add(pcb);
    addEdges(group, pcb.geometry, '#0f2d1b', 0.45, 25, clippingPlanes);
    // Corner M2.5 mounting pads
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (pt) {
      var m = cylMesh(0.2, 0.2, 0.32, 12, '#d9b44a', { metalness: 0.75, roughness: 0.25 }, clippingPlanes);
      m.rotation.x = Math.PI / 2;
      m.position.set(pt[0] * w * 0.39, pt[1] * h * 0.39, -d * 0.38);
      group.add(m);
    });
    // Silver anodized tripod mount block
    var tripod = boxMesh(w * 0.62, h * 0.36, d * 0.24, '#aeb6bf', { metalness: 0.82, roughness: 0.28 }, clippingPlanes);
    tripod.position.set(0, -h * 0.3, -d * 0.18);
    group.add(tripod);
    // CS-mount base ring
    var cs = cylMesh(1.32, 1.38, d * 0.26, 24, '#212529', { metalness: 0.45, roughness: 0.38 }, clippingPlanes);
    cs.rotation.x = Math.PI / 2;
    cs.position.z = -d * 0.18;
    group.add(cs);
    // 6mm lens barrel (stepped knurled rings)
    var barrel = cylMesh(1.48, 1.48, d * 0.46, 24, '#16191d', { metalness: 0.35, roughness: 0.45 }, clippingPlanes);
    barrel.rotation.x = Math.PI / 2;
    barrel.position.z = d * 0.12;
    group.add(barrel);
    var accentRing = cylMesh(1.5, 1.5, 0.16, 24, '#c8d0d8', { metalness: 0.85, roughness: 0.22 }, clippingPlanes);
    accentRing.rotation.x = Math.PI / 2;
    accentRing.position.z = d * 0.04;
    group.add(accentRing);
    // Front coated optical glass element
    var glass = cylMesh(1.12, 1.12, 0.12, 24, '#1d4ed8', { metalness: 0.25, roughness: 0.08, opacity: 0.88, transparent: true }, clippingPlanes);
    glass.rotation.x = Math.PI / 2;
    glass.position.z = d * 0.36;
    group.add(glass);
  }

  function buildLCD1602I2C(item, group, clippingPlanes) {
    var w = item.sx || 8.0, h = item.sy || 3.6, d = item.sz || 1.9;
    var pcb = boxMesh(w, h, 0.22, '#1e6f50', { roughness: 0.44 }, clippingPlanes);
    pcb.position.z = -d * 0.08;
    group.add(pcb);
    addEdges(group, pcb.geometry, '#124330', 0.45, 25, clippingPlanes);
    // 4 corner M3 holes
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (pt) {
      var pad = cylMesh(0.24, 0.24, 0.25, 12, '#d8b44e', { metalness: 0.72, roughness: 0.28 }, clippingPlanes);
      pad.rotation.x = Math.PI / 2;
      pad.position.set(pt[0] * (w / 2 - 0.35), pt[1] * (h / 2 - 0.35), -d * 0.08);
      group.add(pad);
    });
    // Black front metal bezel
    var bezel = boxMesh(w * 0.89, h * 0.67, 0.65, '#1b1f24', { metalness: 0.55, roughness: 0.32 }, clippingPlanes);
    bezel.position.z = 0.28;
    group.add(bezel);
    // Blue backlit LCD screen face
    var scrMat = new THREE.MeshStandardMaterial({
      map: getLcd1602ScreenTexture(),
      emissive: new THREE.Color('#0b5fd1'),
      emissiveMap: getLcd1602ScreenTexture(),
      emissiveIntensity: 0.32,
      roughness: 0.2,
      metalness: 0.05,
      clippingPlanes: clippingPlanes || []
    });
    var scr = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.8, h * 0.48), scrMat);
    scr.position.z = 0.615;
    group.add(scr);
    // Rear PCF8574 I2C backpack
    var bp = boxMesh(w * 0.52, h * 0.53, 0.26, '#1c2026', { roughness: 0.55 }, clippingPlanes);
    bp.position.set(w * 0.12, 0.0, -0.45);
    group.add(bp);
    // Blue contrast trimmer potentiometer on backpack
    var pot = boxMesh(0.7, 0.7, 0.38, '#1971c2', { roughness: 0.45 }, clippingPlanes);
    pot.position.set(w * 0.24, 0.3, -0.68);
    group.add(pot);
    // 4-pin I2C header (GND/VCC/SDA/SCL)
    for (var i = 0; i < 4; i++) {
      var p = boxMesh(0.08, 0.08, 0.6, '#e2c15d', { metalness: 0.82, roughness: 0.24 }, clippingPlanes);
      p.position.set(-w * 0.12, -0.45 + i * 0.254, -0.68);
      group.add(p);
    }
  }

  function buildServoSF006C(item, group, clippingPlanes) {
    var w = item.sx || 3.25, h = item.sy || 2.73, d = item.sz || 1.63;
    var body = boxMesh(w, h * 0.76, d, item.color || '#2b303a', { roughness: 0.42 }, clippingPlanes);
    body.position.y = -h * 0.08;
    group.add(body);
    addEdges(group, body.geometry, '#111418', 0.45, 25, clippingPlanes);
    // Side mounting ears
    var ear = boxMesh(w * 1.32, h * 0.1, d, '#252a33', { roughness: 0.45 }, clippingPlanes);
    ear.position.y = h * 0.16;
    group.add(ear);
    // SunFounder amber/yellow label stripe on front face
    var lbl = boxMesh(w * 0.68, h * 0.24, 0.04, '#f59f00', { roughness: 0.5 }, clippingPlanes);
    lbl.position.set(-w * 0.08, -h * 0.08, d / 2 + 0.02);
    group.add(lbl);
    // Clutch collar + metal output spline
    var collar = cylMesh(d * 0.36, d * 0.4, h * 0.18, 18, '#3d4450', { roughness: 0.38 }, clippingPlanes);
    collar.position.set(w * 0.22, h * 0.36, 0);
    group.add(collar);
    var spline = cylMesh(d * 0.16, d * 0.16, h * 0.1, 14, '#c8d0d8', { metalness: 0.85, roughness: 0.2 }, clippingPlanes);
    spline.position.set(w * 0.22, h * 0.45, 0);
    group.add(spline);
    // White servo horn arm
    var horn = boxMesh(w * 0.74, h * 0.09, d * 0.28, '#f8f9fa', { roughness: 0.48 }, clippingPlanes);
    horn.position.set(w * 0.44, h * 0.46, 0);
    group.add(horn);
  }

  function buildHumidWick(item, group, clippingPlanes) {
    var w = item.sx || 9.6, h = item.sy || 10.0, d = item.sz || 0.8;
    // Soft white non-woven fabric wrap sheet
    var wrap = boxMesh(w, h, d, '#f1f3f5', { roughness: 0.92, opacity: 0.92, transparent: true }, clippingPlanes);
    group.add(wrap);
    addEdges(group, wrap.geometry, '#ced4da', 0.45, 25, clippingPlanes);
    // 4 internal vertical cotton humidifier filter cores (Ø8mm each)
    for (var i = 0; i < 4; i++) {
      var xPos = -w * 0.36 + i * (w * 0.24);
      var core = cylMesh(Math.min(0.4, d * 0.48), Math.min(0.4, d * 0.48), h * 0.99, 14, '#e4dfd5', { roughness: 0.95 }, clippingPlanes);
      core.position.set(xPos, 0, 0);
      group.add(core);
    }
    // Thin elastic/stitch bands holding the non-woven wrap
    [-h * 0.32, h * 0.32].forEach(function (by) {
      var band = boxMesh(w * 1.01, 0.22, d * 1.04, '#cbd5e1', { roughness: 0.75 }, clippingPlanes);
      band.position.y = by;
      group.add(band);
    });
  }

  var _megaShieldV2TopTex = null;

  var _megaShieldV2BotTex = null;

  function getMegaShieldV2TopTexture() {
    if (_megaShieldV2TopTex) return _megaShieldV2TopTex;
    var CW = 1024, CH = 594;
    var canvas = document.createElement('canvas');
    canvas.width = CW; canvas.height = CH;
    var ctx = canvas.getContext('2d');
    var W = 10.0, D = 5.8;
    var px = function (bx) { return ((bx + W / 2) / W) * CW; };
    var py = function (bz) { return ((bz + D / 2) / D) * CH; };

    // Deep cobalt navy blue soldermask
    var g = ctx.createLinearGradient(0, 0, CW, CH);
    g.addColorStop(0, '#174596');
    g.addColorStop(0.55, '#123A80');
    g.addColorStop(1, '#0D2B61');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, CW, CH);

    // Subtle PCB bus routing traces
    ctx.strokeStyle = 'rgba(42, 108, 214, 0.45)';
    ctx.lineWidth = 2.6;
    [-1.4, 0.0, 1.4].forEach(function (rz) {
      ctx.beginPath(); ctx.moveTo(px(-3.4), py(rz)); ctx.lineTo(px(3.9), py(rz)); ctx.stroke();
    });
    [-2.5, -1.2, 0.1, 1.4, 2.7].forEach(function (rx) {
      ctx.beginPath(); ctx.moveTo(px(rx), py(-2.3)); ctx.lineTo(px(rx), py(2.4)); ctx.stroke();
    });

    function drawPadRow(xCenter, bz, count, pitch, labels, lblYOff, lblFs, headerTxt, headerYOff) {
      var sx0 = xCenter - ((count - 1) * pitch) / 2;
      var rw = (count - 1) * pitch + 0.24;
      ctx.strokeStyle = 'rgba(241, 245, 249, 0.85)';
      ctx.lineWidth = 1.6;
      ctx.strokeRect(px(sx0 - 0.12), py(bz - 0.11), (rw / W) * CW, (0.22 / D) * CH);
      if (headerTxt) {
        ctx.fillStyle = '#f1f5f9';
        ctx.font = 'bold 11px sans-serif';
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.fillText(headerTxt, px(xCenter), py(bz + headerYOff));
      }
      for (var i = 0; i < count; i++) {
        var cx = px(sx0 + i * pitch), cy = py(bz);
        ctx.beginPath(); ctx.arc(cx, cy, 6.2, 0, Math.PI * 2); ctx.fillStyle = '#d8e0e8'; ctx.fill();
        ctx.beginPath(); ctx.arc(cx, cy, 2.7, 0, Math.PI * 2); ctx.fillStyle = '#0a224d'; ctx.fill();
        if (labels && labels[i]) {
          ctx.fillStyle = '#f8fafc';
          ctx.font = 'bold ' + (lblFs || 9.5) + 'px sans-serif';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(labels[i], cx, py(bz + lblYOff));
        }
      }
    }

    // Top 3 pass-through pad blocks aligned to Mega 2560 top sockets
    drawPadRow(-2.006, -2.56, 8, 0.254, ['AREF','GND','13','12','11','10','9','8'], 0.23, 8.2);
    drawPadRow( 0.16,  -2.56, 8, 0.254, ['7','6','5','4','3','2','TX0','RX0'], 0.23, 9.0);
    drawPadRow( 2.36,  -2.56, 8, 0.254, ['TX3','RX3','TX2','RX2','TX1','RX1','SDA','SCL'], 0.23, 8.0);
    ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(px(-2.40), py(-2.22)); ctx.lineTo(px(0.32), py(-2.22)); ctx.stroke();
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 10.5px sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('PWM', px(-1.04), py(-2.12));

    // Left column silkscreen
    ctx.fillStyle = '#fde68a'; ctx.font = 'bold 11px sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('PWR_SEL', px(-4.15), py(-1.26));
    ctx.save();
    ctx.translate(px(-4.72), py(-0.56)); ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 10px sans-serif'; ctx.fillText('GND', 0, 0);
    ctx.restore();
    ctx.save();
    ctx.translate(px(-4.72), py(0.02)); ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = '#fde68a'; ctx.font = 'bold 10px sans-serif'; ctx.fillText('VCC', 0, 0);
    ctx.restore();
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 11.5px sans-serif';
    ctx.fillText('RESET', px(-4.15), py(0.45));
    ctx.fillStyle = '#ffffff'; ctx.font = 'bold 12px sans-serif';
    ctx.fillText('Arduino MEGA', px(-4.15), py(1.38));
    ctx.fillStyle = '#dbeafe'; ctx.font = 'bold 11.5px sans-serif';
    ctx.fillText('Sensor Shield', px(-4.15), py(1.56));
    ctx.fillStyle = '#fde68a'; ctx.font = 'bold 12px sans-serif';
    ctx.fillText('v2.0', px(-4.15), py(1.74));
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 11px sans-serif';
    ctx.fillText('ICSP', px(-4.15), py(2.60));

    // 18 G/V/S block labels
    var blockX = [-2.52, -1.36, -0.20, 0.96, 2.12, 3.28];
    var mRows = [
      { zc: -1.48, lbls: [['AREF','GND','13','12'],['11','10','9','8'],['7','6','5','4'],['3','2','1','0'],['14','15','16','17'],['18','19','20','21']], sec: 'DIGITAL', secX: 0.38 },
      { zc: -0.22, lbls: [['22','23','24','25'],['26','27','28','29'],['30','31','32','33'],['34','35','36','37'],['38','39','40','41'],['42','43','44','45']], sec: 'ANALOG',  secX: 1.54 },
      { zc:  1.04, lbls: [['46','47','48','49'],['50','51','52','53'],['A0','A1','A2','A3'],['A4','A5','A6','A7'],['A8','A9','A10','A11'],['A12','A13','A14','A15']], sec: null }
    ];
    mRows.forEach(function (mr) {
      ['G', 'V', 'S'].forEach(function (rk, ri) {
        ctx.fillStyle = rk === 'G' ? '#cbd5e1' : (rk === 'V' ? '#fca5a5' : '#fde68a');
        ctx.font = 'bold 11.5px sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(rk, px(-3.16), py(mr.zc + (ri - 1) * 0.254));
      });
      mr.lbls.forEach(function (cols, bi) {
        var bx = blockX[bi];
        cols.forEach(function (txt, ci) {
          var cx = px(bx + (ci - 1.5) * 0.254);
          ctx.fillStyle = '#f8fafc';
          ctx.font = 'bold ' + (txt.length >= 3 ? 8.2 : 10.5) + 'px sans-serif';
          ctx.textAlign = 'center';
          ctx.fillText(txt, cx, py(mr.zc + 0.50));
        });
      });
      if (mr.sec) {
        ctx.fillStyle = '#dbeafe'; ctx.font = 'bold 11.5px sans-serif'; ctx.textAlign = 'center';
        ctx.fillText(mr.sec, px(mr.secX), py(mr.zc + 0.70));
      }
    });

    // Bottom peripheral labels + pass-through pad rows
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 10.5px sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('Bluetooth +', px(-1.42), py(1.78));
    ctx.fillText('SD Card +',   px( 0.26), py(1.78));
    ctx.fillText('APC220 -',    px( 2.02), py(1.78));
    ctx.fillStyle = '#bbf7d0';
    ctx.fillText('PWR',         px( 3.36), py(1.78));
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 10px sans-serif';
    ctx.fillText('URF01 +',     px(-2.40), py(2.26));

    drawPadRow(-1.12, 2.58, 6, 0.254, ['RST','3V3','5V','GND','GND','VIN'], -0.22, 7.6);
    drawPadRow( 0.68, 2.58, 8, 0.254, ['0','1','2','3','4','5','6','7'], -0.22, 8.6, 'ANALOG IN', 0.205);
    drawPadRow( 2.74, 2.58, 8, 0.254, ['8','9','10','11','12','13','14','15'], -0.22, 8.4);

    // Right 2×18 pass-through pad column (matches Arduino Mega 2560: 5V/5V, 22..53, GND/GND)
    ctx.save();
    ctx.translate(px(3.92), py(0)); ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = '#dbeafe'; ctx.font = 'bold 10.5px sans-serif'; ctx.fillText('DIGITAL', 0, 0);
    ctx.restore();
    ctx.strokeStyle = 'rgba(241, 245, 249, 0.85)'; ctx.lineWidth = 1.5;
    ctx.strokeRect(px(4.12), py(-2.38), (0.56 / W) * CW, (4.76 / D) * CH);
    for (var ri = 0; ri < 18; ri++) {
      var pz = -2.16 + ri * 0.254;
      [4.27, 4.53].forEach(function (pxv) {
        ctx.beginPath(); ctx.arc(px(pxv), py(pz), 5.6, 0, Math.PI * 2); ctx.fillStyle = '#d8e0e8'; ctx.fill();
        ctx.beginPath(); ctx.arc(px(pxv), py(pz), 2.5, 0, Math.PI * 2); ctx.fillStyle = '#0a224d'; ctx.fill();
      });
      var lLbl = ri === 0 ? '5V' : (ri === 17 ? 'GND' : String(20 + ri * 2));
      var rLbl = ri === 0 ? '5V' : (ri === 17 ? 'GND' : String(21 + ri * 2));
      ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 7.6px sans-serif';
      ctx.textAlign = 'right'; ctx.fillText(lLbl, px(4.10), py(pz));
      ctx.textAlign = 'left';  ctx.fillText(rLbl, px(4.70), py(pz));
    }

    _megaShieldV2TopTex = makeSharedCanvasTex(canvas);
    return _megaShieldV2TopTex;
  }

  function getMegaShieldV2BottomTexture() {
    if (_megaShieldV2BotTex) return _megaShieldV2BotTex;
    var CW = 1024, CH = 594;
    var canvas = document.createElement('canvas');
    canvas.width = CW; canvas.height = CH;
    var ctx = canvas.getContext('2d');
    var W = 10.0, D = 5.8;
    var px = function (bx) { return ((bx + W / 2) / W) * CW; };
    var py = function (bz) { return ((bz + D / 2) / D) * CH; };

    ctx.fillStyle = '#0E306B';
    ctx.fillRect(0, 0, CW, CH);

    // Copper routing lines
    ctx.strokeStyle = 'rgba(37, 99, 200, 0.5)';
    ctx.lineWidth = 2.4;
    [-1.48, -0.22, 1.04].forEach(function (rz) {
      ctx.beginPath(); ctx.moveTo(px(-3.6), py(rz)); ctx.lineTo(px(4.1), py(rz)); ctx.stroke();
    });

    // 18 blocks × 12 silver solder pad dots = 216 dots
    var blockX = [-2.52, -1.36, -0.20, 0.96, 2.12, 3.28];
    [-1.48, -0.22, 1.04].forEach(function (zc) {
      blockX.forEach(function (bx) {
        for (var ix = 0; ix < 4; ix++) {
          for (var iz = 0; iz < 3; iz++) {
            var sx = px(bx + (ix - 1.5) * 0.254);
            var sy = py(zc + (iz - 1) * 0.254);
            ctx.beginPath(); ctx.arc(sx, sy, 5.2, 0, Math.PI * 2); ctx.fillStyle = '#d4dce4'; ctx.fill();
            ctx.beginPath(); ctx.arc(sx, sy, 1.8, 0, Math.PI * 2); ctx.fillStyle = '#64748b'; ctx.fill();
          }
        }
      });
    });

    // White RoHS check logo (top-left of underside)
    ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 2.6;
    ctx.strokeRect(px(-4.35), py(-2.22), 92, 42);
    ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 20px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText('✓ RoHS', px(-4.35) + 46, py(-2.22) + 21);

    ctx.fillStyle = '#93c5fd'; ctx.font = 'bold 14px sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('MEGA Sensor Shield V2.0 · 100×58mm', px(0.2), py(2.12));

    _megaShieldV2BotTex = makeSharedCanvasTex(canvas);
    return _megaShieldV2BotTex;
  }

  function buildMegaSensorShieldV2(item, group, clippingPlanes) {
    // Arduino Mega Sensor Shield V2.0 — 100 × 58 × 20 mm
    // Vertical stack: 9.5 mm downward stacking pins + 1.6 mm PCB + 8.9 mm top blue screw terminal/headers = 20.0 mm
    var w = Math.max(2, Number(item.sx) || 10.0);
    var h = Math.max(0.6, Number(item.sy) || 2.0);
    var d = Math.max(2, Number(item.sz) || 5.8);
    var op = item.opacity !== undefined ? Number(item.opacity) : 1;
    var isTrans = op < 0.999;

    function mOpts(extra) {
      var o = Object.assign({}, extra || {});
      if (isTrans) { o.opacity = op; o.transparent = true; }
      return o;
    }

    var W = 10.0, D = 5.8, H = 2.0, pcbT = 0.16;
    var yBot = -0.05;          // -1.00 to -0.05 = 9.5 mm downward stacking pins
    var yTop = yBot + pcbT;    // +0.11 (+0.11 to +1.00 = 8.9 mm top terminal/headers)

    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    // 1. Stepped-notch PCB (100 × 58 × 1.6 mm) + 4 corner mounting holes
    var shape = new THREE.Shape();
    shape.moveTo(-5.00,  2.90);
    shape.lineTo(-5.00, -2.90);
    shape.lineTo( 4.75, -2.90);
    shape.lineTo( 4.75, -2.36);
    shape.lineTo( 5.00, -2.11);
    shape.lineTo( 5.00,  0.80);
    shape.lineTo( 4.75,  1.05);
    shape.lineTo( 4.75,  2.90);
    shape.closePath();

    var holePts = [[-4.64, -2.56], [3.62, -2.56], [-3.28, 2.58], [4.38, 2.60]];
    holePts.forEach(function (hp) {
      var p = new THREE.Path();
      p.absarc(hp[0], -hp[1], 0.155, 0, Math.PI * 2, true);
      shape.holes.push(p);
    });

    var pcbGeo = new THREE.ExtrudeGeometry(shape, { depth: pcbT, bevelEnabled: false, curveSegments: 16 });
    pcbGeo.rotateX(-Math.PI / 2);
    var pcbMesh = new THREE.Mesh(pcbGeo, makeStandardMat('#143A82', mOpts({ roughness: 0.42, metalness: 0.08 }), clippingPlanes));
    pcbMesh.position.y = yBot;
    pcbMesh.castShadow = !isTrans;
    pcbMesh.receiveShadow = true;
    root.add(pcbMesh);

    var topGeo = new THREE.ShapeGeometry(shape, 16);
    var tPos = topGeo.attributes.position, tUv = topGeo.attributes.uv;
    for (var ti = 0; ti < tPos.count; ti++) tUv.setXY(ti, (tPos.getX(ti) + W / 2) / W, (tPos.getY(ti) + D / 2) / D);
    tUv.needsUpdate = true;
    topGeo.rotateX(-Math.PI / 2);
    var topCap = new THREE.Mesh(topGeo, makeStandardMat('#ffffff', mOpts({ map: getMegaShieldV2TopTexture(), roughness: 0.36, metalness: 0.06 }), clippingPlanes));
    topCap.position.y = yTop + 0.004;
    topCap.receiveShadow = true;
    root.add(topCap);

    var botGeo = new THREE.ShapeGeometry(shape, 16);
    var bPos = botGeo.attributes.position, bUv = botGeo.attributes.uv;
    for (var bi = 0; bi < bPos.count; bi++) bUv.setXY(bi, (bPos.getX(bi) + W / 2) / W, (D / 2 - bPos.getY(bi)) / D);
    bUv.needsUpdate = true;
    botGeo.rotateX(-Math.PI / 2);
    if (botGeo.index) {
      var idx = botGeo.index.array;
      for (var ii = 0; ii < idx.length; ii += 3) { var tmp = idx[ii + 1]; idx[ii + 1] = idx[ii + 2]; idx[ii + 2] = tmp; }
      botGeo.index.needsUpdate = true;
    }
    botGeo.computeVertexNormals();
    var botCap = new THREE.Mesh(botGeo, makeStandardMat('#ffffff', mOpts({ map: getMegaShieldV2BottomTexture(), roughness: 0.45, metalness: 0.05 }), clippingPlanes));
    botCap.position.y = yBot - 0.004;
    root.add(botCap);

    var ringMat = makeStandardMat('#c8d0d8', mOpts({ metalness: 0.78, roughness: 0.28, side: THREE.DoubleSide }), clippingPlanes);
    holePts.forEach(function (hp) {
      var r = new THREE.Mesh(new THREE.CylinderGeometry(0.158, 0.158, pcbT + 0.008, 16, 1, true), ringMat);
      r.position.set(hp[0], yBot + pcbT / 2, hp[1]);
      root.add(r);
    });

    // 2. Merged BufferGeometry batches for high-performance rendering of 300+ pins & black bases (2 draw calls!)
    var blkPos = [], blkNrm = [];
    var pinPos = [], pinNrm = [];
    function pushMergedBox(posArr, nrmArr, cx, cy, cz, sx, sy, sz) {
      var hx = sx / 2, hy = sy / 2, hz = sz / 2;
      var xA = cx - hx, xB = cx + hx, yA = cy - hy, yB = cy + hy, zA = cz - hz, zB = cz + hz;
      var faces = [
        [[xA,yB,zA],[xA,yB,zB],[xB,yB,zB],[xB,yB,zA],[0,1,0]],
        [[xA,yA,zA],[xB,yA,zA],[xB,yA,zB],[xA,yA,zB],[0,-1,0]],
        [[xA,yB,zA],[xA,yA,zA],[xA,yA,zB],[xA,yB,zB],[-1,0,0]],
        [[xB,yB,zA],[xB,yB,zB],[xB,yA,zB],[xB,yA,zA],[1,0,0]],
        [[xA,yB,zB],[xA,yA,zB],[xB,yA,zB],[xB,yB,zB],[0,0,1]],
        [[xA,yB,zA],[xB,yB,zA],[xB,yA,zA],[xA,yA,zA],[0,0,-1]]
      ];
      faces.forEach(function (fc) {
        var v0 = fc[0], v1 = fc[1], v2 = fc[2], v3 = fc[3], n = fc[4];
        posArr.push(v0[0],v0[1],v0[2], v1[0],v1[1],v1[2], v2[0],v2[1],v2[2],
                    v0[0],v0[1],v0[2], v2[0],v2[1],v2[2], v3[0],v3[1],v3[2]);
        for (var ni = 0; ni < 6; ni++) nrmArr.push(n[0], n[1], n[2]);
      });
    }
    function addMaleHeader(xc, zc, colsX, rowsZ) {
      var p = 0.254;
      pushMergedBox(blkPos, blkNrm, xc, yTop + 0.125, zc, colsX * p, 0.25, rowsZ * p);
      for (var ix = 0; ix < colsX; ix++) {
        for (var iz = 0; iz < rowsZ; iz++) {
          var gx = xc - ((colsX - 1) * p) / 2 + ix * p;
          var gz = zc - ((rowsZ - 1) * p) / 2 + iz * p;
          pushMergedBox(pinPos, pinNrm, gx, yTop + 0.44, gz, 0.064, 0.78, 0.064);
        }
      }
    }
    function addDownwardStackHeader(xc, zc, colsX, rowsZ) {
      var p = 0.254;
      pushMergedBox(blkPos, blkNrm, xc, yBot - 0.125, zc, colsX * p, 0.25, rowsZ * p);
      for (var ix = 0; ix < colsX; ix++) {
        for (var iz = 0; iz < rowsZ; iz++) {
          var gx = xc - ((colsX - 1) * p) / 2 + ix * p;
          var gz = zc - ((rowsZ - 1) * p) / 2 + iz * p;
          pushMergedBox(pinPos, pinNrm, gx, -0.525, gz, 0.064, 0.95, 0.064); // reaches y = -1.00 (exact 20 mm total height)
        }
      }
    }

    // 18 G/V/S 3×4 male header blocks = 216 pins
    var blockX = [-2.52, -1.36, -0.20, 0.96, 2.12, 3.28];
    [-1.48, -0.22, 1.04].forEach(function (zc) {
      blockX.forEach(function (bx) { addMaleHeader(bx, zc, 4, 3); });
    });

    // Left PWR_SEL jumper cap + ICSP 2×3 male header
    pushMergedBox(blkPos, blkNrm, -4.15, yTop + 0.30, -1.55, 0.56, 0.60, 0.28);
    addMaleHeader(-4.15, 2.15, 3, 2);

    // Bottom peripheral headers: URF01 (4P), Bluetooth (6P), SD Card (6P 90° right-angle), APC220 (7P female socket)
    addMaleHeader(-2.40, 2.58, 4, 1);
    addMaleHeader(-1.42, 2.02, 6, 1);
    // SD Card 90° right-angle pins protruding forward (+Z)
    pushMergedBox(blkPos, blkNrm, 0.26, yTop + 0.125, 1.94, 6 * 0.254, 0.25, 0.24);
    for (var sdi = 0; sdi < 6; sdi++) {
      var sdx = 0.26 - (5 * 0.254) / 2 + sdi * 0.254;
      pushMergedBox(pinPos, pinNrm, sdx, yTop + 0.14, 2.22, 0.064, 0.064, 0.42);
    }
    // APC220 7-pin black female socket body (beveled cavity hints added below)
    pushMergedBox(blkPos, blkNrm, 2.02, yTop + 0.425, 2.02, 7 * 0.254, 0.85, 0.254);

    // 7 downward stacking male pin blocks aligned millimeter-for-millimeter with buildArduinoMega sockets
    addDownwardStackHeader( 2.36,   -2.38, 8, 1);
    addDownwardStackHeader( 0.16,   -2.38, 8, 1);
    addDownwardStackHeader(-2.006,  -2.38, 8, 1);
    addDownwardStackHeader(-1.586,   2.38, 6, 1);
    addDownwardStackHeader( 0.32,    2.38, 8, 1);
    addDownwardStackHeader( 2.46,    2.38, 8, 1);
    addDownwardStackHeader( 4.34,    0.0,  2, 18);

    var blkGeo = new THREE.BufferGeometry();
    blkGeo.setAttribute('position', new THREE.Float32BufferAttribute(blkPos, 3));
    blkGeo.setAttribute('normal',   new THREE.Float32BufferAttribute(blkNrm, 3));
    var blkMesh = new THREE.Mesh(blkGeo, makeStandardMat('#1b1f24', mOpts({ roughness: 0.56 }), clippingPlanes));
    blkMesh.castShadow = !isTrans;
    blkMesh.receiveShadow = true;
    root.add(blkMesh);

    var pinGeo = new THREE.BufferGeometry();
    pinGeo.setAttribute('position', new THREE.Float32BufferAttribute(pinPos, 3));
    pinGeo.setAttribute('normal',   new THREE.Float32BufferAttribute(pinNrm, 3));
    var pinMesh = new THREE.Mesh(pinGeo, makeStandardMat('#d8e0e8', mOpts({ metalness: 0.88, roughness: 0.18 }), clippingPlanes));
    root.add(pinMesh);

    // APC220 top dark socket hole accents
    var cavMat = makeStandardMat('#08090b', mOpts({ roughness: 0.95 }), clippingPlanes);
    for (var ai = 0; ai < 7; ai++) {
      var ax = 2.02 - 3 * 0.254 + ai * 0.254;
      var cav = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.02, 0.11), cavMat);
      cav.position.set(ax, yTop + 0.855, 2.02);
      root.add(cav);
    }

    // 3. Blue 2-pin screw terminal block (height = 8.9 mm -> reaches exact y = +1.00!)
    var term = boxMesh(0.92, 0.89, 1.08, '#1F82D6', mOpts({ roughness: 0.42, metalness: 0.05 }), clippingPlanes);
    term.position.set(-4.15, yTop + 0.445, -0.28);
    root.add(term);
    [-0.55, -0.01].forEach(function (tz) {
      var entry = boxMesh(0.12, 0.34, 0.32, '#0d2238', mOpts({ roughness: 0.9 }), clippingPlanes);
      entry.position.set(-4.58, yTop + 0.30, tz);
      root.add(entry);
      var scr = cylMesh(0.16, 0.16, 0.05, 16, '#d8e0e8', mOpts({ metalness: 0.88, roughness: 0.2 }), clippingPlanes);
      scr.position.set(-4.15, yTop + 0.89, tz);
      root.add(scr);
      var sl1 = boxMesh(0.22, 0.02, 0.04, '#343a40', mOpts({ roughness: 0.7 }), clippingPlanes);
      sl1.position.set(-4.15, yTop + 0.918, tz);
      root.add(sl1);
      var sl2 = boxMesh(0.04, 0.02, 0.22, '#343a40', mOpts({ roughness: 0.7 }), clippingPlanes);
      sl2.position.set(-4.15, yTop + 0.918, tz);
      root.add(sl2);
    });

    // 4. RESET tactile switch (6×6 mm silver housing + black round plunger)
    var rstBase = boxMesh(0.60, 0.28, 0.60, '#d2d9e0', mOpts({ metalness: 0.78, roughness: 0.28 }), clippingPlanes);
    rstBase.position.set(-4.15, yTop + 0.14, 0.88);
    root.add(rstBase);
    var rstBtn = cylMesh(0.175, 0.175, 0.22, 16, '#1f2328', mOpts({ roughness: 0.45 }), clippingPlanes);
    rstBtn.position.set(-4.15, yTop + 0.32, 0.88);
    root.add(rstBtn);

    // 5. PWR green SMD LED + 102 resistor
    var pwrLed = boxMesh(0.22, 0.10, 0.14, '#22c55e', mOpts({ emissive: '#15803d', emissiveIntensity: 0.45, roughness: 0.3 }), clippingPlanes);
    pwrLed.position.set(3.26, yTop + 0.05, 2.02);
    root.add(pwrLed);
    var pwrRes = boxMesh(0.22, 0.08, 0.12, '#1b1f24', mOpts({ roughness: 0.55 }), clippingPlanes);
    pwrRes.position.set(3.58, yTop + 0.04, 2.02);
    root.add(pwrRes);
  }

  function buildFanBoard12V(item, group, clippingPlanes) {
    var w = item.sx || 7.0, h = item.sy || 1.8, d = item.sz || 5.0;
    var pcb = boxMesh(w, 0.2, d, '#2f6f44', { roughness: 0.65 }, clippingPlanes);
    pcb.position.y = -h * 0.35;
    group.add(pcb);
    addEdges(group, pcb.geometry, '#1d472b', 0.45, 25, clippingPlanes);
    // 3x 4-pin fan headers (F1, F2, F3)
    [-1.9, 0, 1.9].forEach(function (hx) {
      var hdr = boxMesh(1.25, 0.55, 0.55, '#1e2228', { roughness: 0.45 }, clippingPlanes);
      hdr.position.set(hx, -h * 0.35 + 0.38, -d * 0.28);
      group.add(hdr);
      for (var p = 0; p < 4; p++) {
        var pin = boxMesh(0.08, 0.72, 0.08, '#e2c15d', { metalness: 0.85, roughness: 0.25 }, clippingPlanes);
        pin.position.set(hx - 0.38 + p * 0.254, -h * 0.35 + 0.48, -d * 0.28);
        group.add(pin);
      }
    });
    // 470uF 35V electrolytic capacitor
    var cap = cylMesh(0.5, 0.5, 1.1, 18, '#1b1f24', { roughness: 0.35 }, clippingPlanes);
    cap.position.set(-w * 0.34, -h * 0.35 + 0.65, d * 0.22);
    group.add(cap);
    var capTop = cylMesh(0.45, 0.45, 0.04, 18, '#ced4da', { metalness: 0.85, roughness: 0.25 }, clippingPlanes);
    capTop.position.set(-w * 0.34, -h * 0.35 + 1.21, d * 0.22);
    group.add(capTop);
    // 6x 10kΩ TACH resistors (tan bodies) + 2x 330Ω PWM protection resistors (blue bodies, v4.6)
    for (var i = 0; i < 6; i++) {
      var r10k = cylMesh(0.11, 0.11, 0.68, 10, '#e3c598', { roughness: 0.5 }, clippingPlanes);
      r10k.rotation.z = Math.PI / 2;
      r10k.position.set(-1.8 + (i % 3) * 1.8, -h * 0.35 + 0.22, i < 3 ? 0.35 : 0.85);
      group.add(r10k);
    }
    [-0.9, 1.2].forEach(function (rx) {
      var r330 = cylMesh(0.13, 0.13, 0.78, 10, '#339af0', { roughness: 0.45 }, clippingPlanes);
      r330.rotation.z = Math.PI / 2;
      r330.position.set(rx, -h * 0.35 + 0.24, 1.65);
      group.add(r330);
    });
  }

  function buildServoBoard5V(item, group, clippingPlanes) {
    var w = item.sx || 7.0, h = item.sy || 1.8, d = item.sz || 5.0;
    var pcb = boxMesh(w, 0.2, d, '#2f6f44', { roughness: 0.65 }, clippingPlanes);
    pcb.position.y = -h * 0.35;
    group.add(pcb);
    addEdges(group, pcb.geometry, '#1d472b', 0.45, 25, clippingPlanes);
    // 4x 470uF 25V electrolytic capacitors (1880uF total)
    for (var c = 0; c < 4; c++) {
      var cap = cylMesh(0.45, 0.45, 1.05, 16, '#1c2b4a', { roughness: 0.38 }, clippingPlanes);
      cap.position.set(-w * 0.36 + c * 1.05, -h * 0.35 + 0.62, -d * 0.26);
      group.add(cap);
      var top = cylMesh(0.4, 0.4, 0.04, 16, '#d0d7e2', { metalness: 0.85, roughness: 0.25 }, clippingPlanes);
      top.position.set(-w * 0.36 + c * 1.05, -h * 0.35 + 1.15, -d * 0.26);
      group.add(top);
    }
    // 7x 5-pin servo headers (H1~H7)
    for (var i = 0; i < 7; i++) {
      var hx = -2.55 + i * 0.85;
      var blk = boxMesh(0.32, 0.32, 1.32, '#1b1f24', { roughness: 0.5 }, clippingPlanes);
      blk.position.set(hx, -h * 0.35 + 0.26, d * 0.16);
      group.add(blk);
      for (var p = 0; p < 5; p++) {
        var pin = boxMesh(0.06, 0.65, 0.06, '#e2c15d', { metalness: 0.85, roughness: 0.25 }, clippingPlanes);
        pin.position.set(hx, -h * 0.35 + 0.46, d * 0.16 - 0.5 + p * 0.25);
        group.add(pin);
      }
    }
    // 5-pin common GND header (v4.4 decision 86)
    var gHdr = boxMesh(1.3, 0.3, 0.3, '#1e2228', { roughness: 0.5 }, clippingPlanes);
    gHdr.position.set(w * 0.28, -h * 0.35 + 0.25, -d * 0.32);
    group.add(gHdr);
  }

  function buildSensorRail5V(item, group, clippingPlanes) {
    var w = item.sx || 8.3, h = item.sy || 1.0, d = item.sz || 5.5;
    var body = boxMesh(w, h * 0.72, d, '#f1f5f9', { roughness: 0.55 }, clippingPlanes);
    body.position.y = -h * 0.1;
    group.add(body);
    addEdges(group, body.geometry, '#94a3b8', 0.4, 25, clippingPlanes);
    // Red + and Blue - power rail stripes along top & bottom edges
    [-d * 0.42, d * 0.34].forEach(function (z) {
      var red = boxMesh(w * 0.94, 0.04, 0.14, '#e03131', {}, clippingPlanes);
      red.position.set(0, h * 0.27, z);
      group.add(red);
      var blu = boxMesh(w * 0.94, 0.04, 0.14, '#1971c2', {}, clippingPlanes);
      blu.position.set(0, h * 0.27, z + 0.42);
      group.add(blu);
    });
    // Central IC trench
    var trench = boxMesh(w * 0.94, 0.06, 0.4, '#cbd5e1', {}, clippingPlanes);
    trench.position.set(0, h * 0.25, 0);
    group.add(trench);
    // 100uF 50V electrolytic + 0.1uF ceramic cap
    var c100 = cylMesh(0.38, 0.38, 0.85, 16, '#1b1f24', {}, clippingPlanes);
    c100.position.set(-w * 0.36, h * 0.6, d * 0.38);
    group.add(c100);
    var cCer = cylMesh(0.22, 0.22, 0.14, 12, '#f08c00', {}, clippingPlanes);
    cCer.rotation.x = Math.PI / 2;
    cCer.position.set(-w * 0.24, h * 0.48, d * 0.38);
    group.add(cCer);
  }

  var _miniBB170Tex = null;

  function getMiniBB170Tex() {
    if (_miniBB170Tex) return _miniBB170Tex;
    var W = 350, H = 460;
    var cv = document.createElement('canvas');
    cv.width = W; cv.height = H;
    var ctx = cv.getContext('2d');
    ctx.fillStyle = '#f5f0e6';
    ctx.fillRect(0, 0, W, H);
    // Subtle outer border
    ctx.strokeStyle = '#c8bfae';
    ctx.lineWidth = 4;
    ctx.strokeRect(4, 4, W - 8, H - 8);
    // Zone highlight tints: S11 (rows 1..8), S12 (rows 10..17)
    var topPad = 24, rowPitch = 25.0;
    ctx.fillStyle = 'rgba(174, 62, 201, 0.08)';
    ctx.fillRect(18, topPad - 10, W - 36, rowPitch * 8 - 4);
    ctx.fillStyle = 'rgba(25, 113, 194, 0.08)';
    ctx.fillRect(18, topPad + rowPitch * 9 - 10, W - 36, rowPitch * 8 - 4);
    // Center DIP trench
    ctx.fillStyle = '#e0d9ca';
    ctx.fillRect(W / 2 - 11, 14, 22, H - 28);
    ctx.strokeStyle = '#b9b09f';
    ctx.lineWidth = 1.5;
    ctx.strokeRect(W / 2 - 11, 14, 22, H - 28);
    // 17 rows x (5 + 5) holes
    var leftCols = [44, 68, 92, 116, 140];
    var rightCols = [210, 234, 258, 282, 306];
    var keyRows = { 1: '#e03131', 5: '#ae3ec9', 8: '#212529', 10: '#e03131', 14: '#1971c2', 17: '#212529' };
    for (var r = 1; r <= 17; r++) {
      var cy = topPad + (r - 1) * rowPitch;
      if (keyRows[r]) {
        ctx.fillStyle = keyRows[r];
        ctx.font = 'bold 12px sans-serif';
        ctx.textAlign = 'right';
        ctx.textBaseline = 'middle';
        ctx.fillText(String(r), 30, cy);
      }
      leftCols.concat(rightCols).forEach(function (cx) {
        ctx.fillStyle = '#252930';
        ctx.fillRect(cx - 5, cy - 5, 10, 10);
        ctx.fillStyle = '#868e96';
        ctx.fillRect(cx - 2, cy - 2, 4, 4);
      });
    }
    // Neat zone labels in center trench
    ctx.save();
    ctx.translate(W / 2, topPad + rowPitch * 3.5);
    ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = '#7048e8';
    ctx.font = 'bold 12px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('S11 (A0)', 0, 0);
    ctx.restore();
    ctx.save();
    ctx.translate(W / 2, topPad + rowPitch * 12.5);
    ctx.rotate(-Math.PI / 2);
    ctx.fillStyle = '#1864ab';
    ctx.font = 'bold 12px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('S12 (A1)', 0, 0);
    ctx.restore();
    _miniBB170Tex = makeSharedCanvasTex(cv);
    return _miniBB170Tex;
  }

  function buildMiniBreadboard170(item, group, clippingPlanes) {
    // Mini Breadboard 170-tie-point (17 rows, 35 × 46 × 9 mm) with 2x 10kΩ axial resistors (v5.1 decision 113)
    var w = Math.max(1.5, Number(item.sx) || 3.5);
    var h = Math.max(0.4, Number(item.sy) || 0.9);
    var d = Math.max(2.0, Number(item.sz) || 4.6);
    var W = 3.5, H = 0.9, D = 4.6;
    var root = new THREE.Group();
    root.scale.set(w / W, h / H, d / D);
    group.add(root);

    var bodyH = 0.85;
    var body = boxMesh(W, bodyH, D, '#f5f0e6', { roughness: 0.62, metalness: 0.02 }, clippingPlanes);
    body.position.y = -H * 0.5 + bodyH * 0.5;
    root.add(body);
    addEdges(root, body.geometry, '#b9b09f', 0.45, 25, clippingPlanes);

    // Top hole grid canvas decal
    var topGeo = new THREE.PlaneGeometry(W - 0.04, D - 0.04);
    var topMat = makeStandardMat('#ffffff', { map: getMiniBB170Tex(), roughness: 0.72 }, clippingPlanes);
    var topPlane = new THREE.Mesh(topGeo, topMat);
    topPlane.rotation.x = -Math.PI / 2;
    topPlane.position.y = body.position.y + bodyH * 0.5 + 0.005;
    root.add(topPlane);

    // Side dovetail tabs (right side) & grooves (left side subtle ribs)
    [-1.1, 1.1].forEach(function (tz) {
      var tab = boxMesh(0.14, bodyH * 0.9, 0.36, '#ebe4d6', { roughness: 0.62 }, clippingPlanes);
      tab.position.set(W / 2 + 0.06, body.position.y, tz);
      root.add(tab);
    });

    // Helper: 3D axial 10kΩ resistor (brown-black-orange-gold) bridging row r1 to r2
    var topY = body.position.y + bodyH * 0.5;
    var rowZ = function (r) { return -D / 2 + 0.24 + (r - 1) * 0.25; };
    function addRes10k(x, r1, r2) {
      var z1 = rowZ(r1), z2 = rowZ(r2), zMid = (z1 + z2) / 2;
      var bodyY = topY + 0.32;
      var resLen = 0.68, resR = 0.115;
      var rBody = cylMesh(resR, resR, resLen, 14, '#e3c598', { roughness: 0.48 }, clippingPlanes);
      rBody.rotation.x = Math.PI / 2;
      rBody.position.set(x, bodyY, zMid);
      root.add(rBody);
      // 4 color bands: brown (1), black (0), orange (x1k), gold (5%)
      var bands = [
        { dz: -0.22, col: '#6b3f1d' },
        { dz: -0.09, col: '#18181b' },
        { dz:  0.04, col: '#e8590c' },
        { dz:  0.22, col: '#d4af37' }
      ];
      bands.forEach(function (b) {
        var bMesh = cylMesh(resR + 0.008, resR + 0.008, 0.055, 14, b.col, { roughness: 0.42 }, clippingPlanes);
        bMesh.rotation.x = Math.PI / 2;
        bMesh.position.set(x, bodyY, zMid + b.dz);
        root.add(bMesh);
      });
      // Vertical leads entering holes + horizontal shoulder segments
      [z1, z2].forEach(function (zl) {
        var vLead = cylMesh(0.025, 0.025, 0.34, 8, '#cbd5e1', { metalness: 0.85, roughness: 0.22 }, clippingPlanes);
        vLead.position.set(x, topY + 0.15, zl);
        root.add(vLead);
      });
      var hLead = cylMesh(0.025, 0.025, Math.abs(z2 - z1), 8, '#cbd5e1', { metalness: 0.85, roughness: 0.22 }, clippingPlanes);
      hLead.rotation.x = Math.PI / 2;
      hLead.position.set(x, bodyY, zMid);
      root.add(hLead);
    }
    // S11 (A0) resistor bridging rows 1..5, S12 (A1) resistor bridging rows 10..14
    addRes10k(-0.82, 1, 5);
    addRes10k(-0.82, 10, 14);
  }

  function buildFuseBlock12V(item, group, clippingPlanes) {
    var w = item.sx || 5.4, h = item.sy || 1.6, d = item.sz || 3.2;
    var base = boxMesh(w, 0.22, d, '#343a40', { roughness: 0.72 }, clippingPlanes);
    base.position.y = -h * 0.38;
    group.add(base);
    // Waterproof ATO 7.5A fuse holder
    var fh = boxMesh(2.0, 1.0, 1.25, '#212529', { roughness: 0.5 }, clippingPlanes);
    fh.position.set(-w * 0.22, 0.05, -d * 0.2);
    group.add(fh);
    var f75 = boxMesh(1.4, 0.6, 0.38, '#a66321', { roughness: 0.35, opacity: 0.9, transparent: true }, clippingPlanes);
    f75.position.set(-w * 0.22, 0.56, -d * 0.2);
    group.add(f75);
    // Inline ATO 2A fan fuse (gray, v4.6 decision 94)
    var f2a = boxMesh(1.45, 0.7, 0.42, '#868e96', { roughness: 0.35, opacity: 0.9, transparent: true }, clippingPlanes);
    f2a.position.set(w * 0.24, 0.22, -d * 0.2);
    group.add(f2a);
    // PCT-212/213/214 lever connectors (gray body + orange levers)
    [-1.4, 0, 1.4].forEach(function (px) {
      var body = boxMesh(1.1, 0.75, 1.05, '#adb5bd', { roughness: 0.55 }, clippingPlanes);
      body.position.set(px, 0.0, d * 0.25);
      group.add(body);
      var lever = boxMesh(0.95, 0.2, 0.5, '#e8590c', { roughness: 0.42 }, clippingPlanes);
      lever.position.set(px, 0.45, d * 0.16);
      group.add(lever);
    });
  }

  function buildEstopButton(item, group, clippingPlanes) {
    // YFROBOT Sensor Module A2 red push button (30 × 22 mm PCB, tactile switch + Ø13 mm red cap + 3-pin V/G/S)
    var w = Math.max(1.2, Number(item.sx) || 3.0);
    var h = Math.max(0.6, Number(item.sy) || 1.5);
    var d = Math.max(1.0, Number(item.sz) || 2.2);
    var pcbT = 0.16;
    var pcb = boxMesh(w, pcbT, d, '#181c24', { roughness: 0.44 }, clippingPlanes);
    pcb.position.y = -h * 0.36;
    group.add(pcb);
    addEdges(group, pcb.geometry, '#0b0e13', 0.45, 25, clippingPlanes);
    // 4 gold corner mounting holes
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (pt) {
      var ring = cylMesh(0.18, 0.18, pcbT + 0.02, 12, '#d8b44e', { metalness: 0.78, roughness: 0.25 }, clippingPlanes);
      ring.position.set(pt[0] * (w / 2 - 0.28), -h * 0.36, pt[1] * (d / 2 - 0.28));
      group.add(ring);
    });
    // Tactile switch square housing
    var base = boxMesh(1.2, 0.45, 1.2, '#343a40', { roughness: 0.5 }, clippingPlanes);
    base.position.set(w * 0.1, -h * 0.36 + pcbT * 0.5 + 0.225, 0);
    group.add(base);
    // Glossy red Ø13mm push button cap
    var cap = cylMesh(0.65, 0.65, 0.68, 22, item.color || '#d92626', { roughness: 0.24, metalness: 0.08 }, clippingPlanes);
    cap.position.set(w * 0.1, -h * 0.36 + pcbT * 0.5 + 0.66, 0);
    group.add(cap);
    // SMD pull-up resistor
    var res = boxMesh(0.24, 0.1, 0.48, '#212529', { roughness: 0.5 }, clippingPlanes);
    res.position.set(-w * 0.2, -h * 0.36 + pcbT * 0.5 + 0.05, 0);
    group.add(res);
    // 3-pin V/G/S male header along left edge
    var hdr = boxMesh(0.28, 0.26, 0.9, '#1c2026', { roughness: 0.5 }, clippingPlanes);
    hdr.position.set(-w * 0.39, -h * 0.36 + pcbT * 0.5 + 0.13, 0);
    group.add(hdr);
    [-0.254, 0, 0.254].forEach(function (pz) {
      var pin = boxMesh(0.06, 0.52, 0.06, '#e2c15d', { metalness: 0.85, roughness: 0.24 }, clippingPlanes);
      pin.position.set(-w * 0.39, -h * 0.36 + pcbT * 0.5 + 0.32, pz);
      group.add(pin);
    });
  }

  /* ---------- 우리 3D와 잇기 ---------- */
  /* 이름 → 만드는 함수. 크기와 방향은 gen_design.js의 SZ 표와 real()에 있어요 */
  var MAKERS = {
    aht20_bmp280: buildAHT20BMP280, dht11: buildDHT11, mq135: buildMQ135, pm_g7: buildPMG7, ppd42ns: buildPPD42NS, sdp810: buildSDP810, hcsr04: buildHCSR04,
    rc522: buildRC522, lcd1602: buildLCD1602I2C, rgb_led: buildRgbLed, button_a2: buildEstopButton, ov5647: buildOV5647, imx477: buildIMX477HQCam,
    fan_120: buildFan, fan_axial: buildFan, sg90: buildServo, sf006c: buildServoSF006C, hepa: buildHepaFilter, wick: buildHumidWick,
    mega: buildArduinoMega, mega_shield: buildMegaSensorShieldV2, rpi4: buildRaspberryPi4, aod4184: buildMosfetHW532,
    fan_board: buildFanBoard12V, servo_board: buildServoBoard5V, sensor_rail: buildSensorRail5V, mini_breadboard: buildMiniBreadboard170, fuse_block: buildFuseBlock12V
  };
  /* 같은 기계 두 가지 모습: 플랩 서보는 혼을 짧게 자른 것을 따로 그려서, 혼과 나사를 뺀 몸통만 써요 */
  MAKERS.sg90_cut = function (item, group, planes) {
    buildServo(item, group, planes);
    [group.children[6], group.children[7]].forEach(function (m) { group.remove(m); });
  };

  /* 아래는 사진과 제품 모양을 보고 그린 단순한 모양이에요. 크기는 gen_design.js에 있어요. */
  function put(group, mesh, x, y, z, rx, ry, rz) { mesh.position.set(x, y, z); mesh.rotation.set(rx || 0, ry || 0, rz || 0); group.add(mesh); return mesh; }
  var GOLD = { metalness: 0.85, roughness: 0.25 }, METAL = { metalness: 0.75, roughness: 0.35 };
  /* 핀 세 개짜리 작은 기판 (x−가 핀 쪽, y+가 부품 면): 기판 + 핀 머리 + 나사 구멍. 돌려주는 값 = 기판 윗면 높이 */
  function pinBoard(item, group, color, holes) {
    var w = item.sx, h = item.sy, d = item.sz, t = 0.16, y = -h / 2 + t;
    put(group, boxMesh(w, t, d, color, { roughness: 0.45 }), 0, y - t / 2, 0);
    put(group, boxMesh(0.25, 0.25, 0.8, '#15181d', {}), -w / 2 + 0.2, y + 0.125, 0);
    [-0.254, 0, 0.254].forEach(function (z) { put(group, boxMesh(0.55, 0.06, 0.06, '#e2c15d', GOLD), -w / 2 + 0.05, y + 0.13, z); });
    (holes || []).forEach(function (p) { put(group, cylMesh(0.16, 0.16, t + 0.02, 16, '#e9ecef', {}), p[0] * w, y - t / 2, p[1] * d); });
    return y;
  }
  MAKERS.touch = function (item, group) {                       // SMARTKIT 터치 센서: 파란 기판 + 둥근 터치 자리
    var y = pinBoard(item, group, '#1c5fb0', [[-0.36, -0.38], [-0.36, 0.38]]), x = item.sx * 0.14;
    put(group, cylMesh(0.72, 0.72, 0.03, 32, '#f1f3f5', {}), x, y + 0.015, 0);
    put(group, cylMesh(0.62, 0.62, 0.04, 32, '#1c5fb0', {}), x, y + 0.025, 0);
    put(group, cylMesh(0.3, 0.3, 0.05, 24, '#f1f3f5', {}), x, y + 0.03, 0);
    put(group, boxMesh(0.35, 0.12, 0.45, '#15181d', {}), -item.sx * 0.24, y + 0.06, 0.45);
  };
  MAKERS.ky012 = function (item, group) {                       // 액티브 부저: 짙은 초록 기판 + 검은 원통 + 흰 스티커
    var y = pinBoard(item, group, '#1f3d2b', [[0.42, -0.4], [0.42, 0.4]]), h = item.sy - 0.16;
    put(group, cylMesh(0.6, 0.6, h, 32, '#141619', { roughness: 0.4 }), 0.22, y + h / 2, 0);
    put(group, cylMesh(0.5, 0.5, 0.02, 32, '#f8f9fa', {}), 0.22, y + h + 0.01, 0);
    put(group, cylMesh(0.1, 0.1, 0.03, 16, '#343a40', {}), 0.22, y + h + 0.015, 0);
  };
  MAKERS.ky021 = function (item, group) {                       // 미니 리드 스위치: 짧은 변 바깥에 뜬 유리관, 금색 다리 2개, 저항 103
    var w = item.sx, y = pinBoard(item, group, '#17191e', [[-0.05, -0.38], [-0.05, 0.38], [0.2, -0.38], [0.2, 0.38]]), x = w / 2 + 0.12;
    put(group, boxMesh(0.16, 0.06, 0.32, '#2b2f36', {}), -0.28, y + 0.03, 0);
    put(group, cylMesh(0.12, 0.12, 1.0, 20, '#c9f2e4', { transparent: true, opacity: 0.6 }), x, y + 0.1, 0, Math.PI / 2);
    put(group, boxMesh(0.03, 0.05, 1.3, '#dee2e6', METAL), x, y + 0.1, 0);
    [-1, 1].forEach(function (k) {
      put(group, boxMesh(0.6, 0.05, 0.05, '#c79a3a', GOLD), x - 0.3, y + 0.1, k * 0.65);
      put(group, boxMesh(0.05, 0.12, 0.35, '#c79a3a', GOLD), x - 0.6, y + 0.06, k * 0.48);
    });
  };
  MAKERS.water_sensor = function (item, group) {                // Water Sensor: 빨간 기판, 은색 줄 10개가 아래, 핀이 위
    var w = item.sx, h = item.sy, t = 0.16, z = -item.sz / 2 + t, red = '#c2182b', i;
    put(group, boxMesh(w, h * 0.7, t, red, { roughness: 0.4 }), 0, -h * 0.15, z - t / 2);
    put(group, boxMesh(w * 0.72, h * 0.18, t, red, { roughness: 0.4 }), 0, h * 0.29, z - t / 2);
    put(group, boxMesh(w, h * 0.12, t, red, { roughness: 0.4 }), 0, h * 0.44, z - t / 2);
    for (i = 0; i < 10; i++) put(group, boxMesh(0.06, h * 0.66, 0.05, '#dee2e6', METAL), (i - 4.5) * w * 0.103, -h * 0.17, z + 0.01);
    [-0.4, 0.4].forEach(function (x) { put(group, cylMesh(0.14, 0.14, t + 0.02, 16, '#e9ecef', {}), x * w, h * 0.45, z - t / 2, Math.PI / 2); });
    put(group, boxMesh(0.8, 0.25, 0.25, '#15181d', {}), 0, h * 0.44, z + 0.12);
    [-0.254, 0, 0.254].forEach(function (x) { put(group, boxMesh(0.06, 0.55, 0.06, '#e2c15d', GOLD), x, h * 0.44 + 0.3, z + 0.12); });
    [[-0.45, '#212529'], [0, '#15181d'], [0.35, '#212529'], [0.6, '#f1f3f5']].forEach(function (p) { put(group, boxMesh(0.14, 0.28, 0.08, p[1], {}), p[0], h * 0.28, z + 0.04); });
  };
  MAKERS.ntc = function (item, group) {                         // NTC: 검은 물방울 머리 + 다리 두 개
    var s = item.sx;
    var bead = new THREE.Mesh(new THREE.SphereGeometry(s * 0.34, 20, 14), new THREE.MeshStandardMaterial({ color: '#1b1e23', roughness: 0.35 }));
    put(group, bead, 0, -s * 0.16, 0);
    [-0.08, 0.08].forEach(function (x) { put(group, cylMesh(0.03, 0.03, s * 0.7, 8, '#e9ecef', METAL), x, s * 0.35, 0); });
  };
  MAKERS.tec1 = function (item, group) {                        // TEC1-12706: 흰 세라믹 판 두 장 사이에 소자 기둥, 빨강 · 검정 선
    var w = item.sx, h = item.sy, d = item.sz, i, j;
    [-1, 1].forEach(function (k) { put(group, boxMesh(w, h * 0.22, d, '#f1f3f5', { roughness: 0.6 }), 0, k * h * 0.39, 0); });
    for (i = 0; i < 8; i++) for (j = 0; j < 8; j++) put(group, boxMesh(w * 0.07, h * 0.56, d * 0.07, '#868e96', METAL), (i - 3.5) * w * 0.115, 0, (j - 3.5) * d * 0.115);
    [[-0.3, '#e03131'], [0.3, '#15181d']].forEach(function (p) { put(group, cylMesh(0.09, 0.09, 1.2, 10, p[1], {}), p[0] * w, 0, d / 2 + 0.5, Math.PI / 2); });
  };
  MAKERS.buckle = function (item, group) {                      // 버클: 걸쇠 판 + 고리 + 레버
    var w = item.sx, h = item.sy, d = item.sz, c = '#adb5bd';
    put(group, boxMesh(w * 0.8, h * 0.42, d * 0.25, c, METAL), 0, -h * 0.29, -d * 0.37);
    put(group, boxMesh(w * 0.8, h * 0.3, d * 0.25, c, METAL), 0, h * 0.35, -d * 0.37);
    [-1, 1].forEach(function (k) { put(group, boxMesh(0.1, h * 0.75, 0.1, '#e9ecef', METAL), k * w * 0.33, h * 0.05, d * 0.05); });
    put(group, boxMesh(w * 0.76, 0.1, 0.1, '#e9ecef', METAL), 0, h * 0.42, d * 0.05);
    put(group, boxMesh(w * 0.62, h * 0.55, d * 0.16, '#868e96', METAL), 0, -h * 0.18, d * 0.2, 0.18);
  };
  MAKERS.handle = function (item, group) {                      // ㄷ자 손잡이
    var w = item.sx, h = item.sy, d = item.sz, r = Math.min(h, d) * 0.28;
    [-1, 1].forEach(function (k) {
      put(group, boxMesh(w * 0.16, h * 0.18, d, '#343a40', {}), k * w * 0.42, -h * 0.41, 0);
      put(group, cylMesh(r, r, h * 0.75, 14, '#212529', {}), k * w * 0.4, -h * 0.05, 0);
    });
    put(group, cylMesh(r, r, w * 0.86, 14, '#212529', {}), 0, h / 2 - r, 0, 0, 0, Math.PI / 2);
  };
  MAKERS.grommet = function (item, group) {                     // 케이블 관통부: 고무 테두리 + 가운데 갈라진 막
    var w = item.sx, h = item.sy, d = item.sz, b = 0.4;
    [-1, 1].forEach(function (k) {
      put(group, boxMesh(w, b, d, '#212529', {}), 0, k * (h - b) / 2, 0);
      put(group, boxMesh(b, h - 2 * b, d, '#212529', {}), k * (w - b) / 2, 0, 0);
      put(group, boxMesh(w - 2 * b, (h - 2 * b) / 2 - 0.06, d * 0.3, '#495057', {}), 0, k * (h - 2 * b) / 4, 0);
    });
  };
  MAKERS.tub = function (item, group) {                         // 이음매 없는 플라스틱 통: 위가 열린 통 + 둥근 테두리
    var w = item.sx, h = item.sy, d = item.sz, t = 0.12, o = { transparent: true, opacity: 0.6 }, c = '#cfe8ff';
    put(group, boxMesh(w - 0.5, t, d - 0.5, c, o), 0, -h / 2 + t / 2, 0);
    [-1, 1].forEach(function (k) {
      put(group, boxMesh(w - 0.4, h, t, c, o), 0, 0, k * (d / 2 - 0.2));
      put(group, boxMesh(t, h, d - 0.4, c, o), k * (w / 2 - 0.2), 0, 0);
      put(group, boxMesh(w, 0.1, 0.3, '#a5d0f5', {}), 0, h / 2 - 0.05, k * (d / 2 - 0.15));
      put(group, boxMesh(0.3, 0.1, d - 0.6, '#a5d0f5', {}), k * (w / 2 - 0.15), h / 2 - 0.05, 0);
    });
  };
  MAKERS.mask_sheet = function (item, group) {                  // 덴탈 마스크 한 장: 얇은 천 + 가로 주름 세 줄
    var w = item.sx, d = item.sz, i;
    put(group, boxMesh(w, item.sy, d, '#eef6fb', { roughness: 0.95 }), 0, 0, 0);
    for (i = 0; i < 3; i++) put(group, boxMesh(w, 0.05, 0.12, '#a9c9dd', { roughness: 0.95 }), 0, item.sy / 2 + 0.02, (i - 1) * d * 0.24);
    [-1, 1].forEach(function (k) { put(group, boxMesh(w, 0.05, 0.3, '#cfe3ef', { roughness: 0.95 }), 0, item.sy / 2 + 0.02, k * (d / 2 - 0.2)); });
  };

  /* ---------- 실물 사진을 보고 다시 그린 모양과 재료 ----------
     사진에서 본 것만 그려요. 실물을 못 본 부품은 단순한 모양 그대로 둬요 (목록: docs/3d/README.md). */
  var RUBBER = { roughness: 0.75 }, SATIN = { roughness: 0.3 }, ALU = '#c9cdd1';
  var tileTex = {};
  /* 재료 무늬 한 칸. 가운데의 흰 점은 무늬 없는 면이 쓰는 자리예요 (그래야 재질 하나로 한 번에 그려요). */
  function tile(name) {
    if (tileTex[name]) return tileTex[name];
    var W = 256, H = name === 'foam' ? 64 : 256, cv = document.createElement('canvas'), g = cv.getContext('2d'), seed = 7, i;
    function rnd() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    cv.width = W; cv.height = H;
    g.fillStyle = '#fff'; g.fillRect(0, 0, W, H);
    if (name === 'foam') {                                       // 자른 면: 잔 알갱이, 위아래는 종이처럼 매끈한 겉면
      g.fillStyle = '#f8f6f1'; g.fillRect(0, 0, W, H);
      for (i = 0; i < 260; i++) { g.strokeStyle = 'rgba(120,112,95,' + (0.05 + rnd() * 0.13) + ')'; g.beginPath(); g.ellipse(rnd() * W, rnd() * H, 4 + rnd() * 6, 4 + rnd() * 4, rnd() * 3, 0, 6.3); g.stroke(); }
      g.fillStyle = '#ddd8cd'; g.fillRect(0, 0, W, 2); g.fillRect(0, H - 2, W, 2);
    } else if (name === 'sponge') {
      for (i = 0; i < 900; i++) { g.fillStyle = 'rgba(0,0,0,' + (0.05 + rnd() * 0.2) + ')'; g.beginPath(); g.arc(rnd() * W, rnd() * H, 1 + rnd() * 3.5, 0, 6.3); g.fill(); }
    } else if (name === 'felt') {
      for (i = 0; i < 700; i++) { var x = rnd() * W, y = rnd() * H, a = rnd() * 6.3; g.strokeStyle = 'rgba(70,65,55,' + (0.05 + rnd() * 0.16) + ')'; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + rnd() * 24 - 12, y + rnd() * 24 - 12, x + Math.cos(a) * 30, y + Math.sin(a) * 30); g.stroke(); }
    } else if (name === 'wood') {
      for (i = 0; i < 90; i++) { g.strokeStyle = 'rgba(110,70,25,' + (0.06 + rnd() * 0.2) + ')'; g.lineWidth = 1 + rnd() * 2; g.beginPath(); var wx = rnd() * W; g.moveTo(wx, 0); g.bezierCurveTo(wx + 5, 80, wx - 5, 170, wx, H); g.stroke(); }
    } else if (name === 'weave') {
      g.fillStyle = '#d8d8d8'; g.fillRect(0, 0, W, H); g.fillStyle = '#9a9a9a';
      for (i = 0; i < 16; i++) for (var j = 0; j < 16; j++) if ((i + j) % 2) g.fillRect(i * 16, j * 16, 14, 14);
    }
    g.fillStyle = '#fff'; g.fillRect(124, H / 2 - 4, 8, 8);
    var t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4;
    return (tileTex[name] = t);
  }
  /* 판 하나: 면마다 무늬를 cm에 맞춰 입히고, 모서리에 옅은 테를 둘러 흰 판끼리도 경계가 보이게 해요.
     ply = 우드락처럼 두께 방향이 있는 판 (0.5cm마다 한 겹), 넓은 면은 매끈해요 */
  function slabGeo(size, ply, per, rim) {
    var pos = [], nor = [], uv = [], col = [], thin = size.indexOf(Math.min.apply(null, size));
    function quad(a, s, u, v, r, shade) {
      var c = [[r[0], r[1]], [r[2], r[1]], [r[2], r[3]], [r[0], r[3]]];
      (s > 0 ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]).forEach(function (k) {
        var p = [0, 0, 0], n = [0, 0, 0]; p[a] = s * size[a] / 2; p[u] = c[k][0]; p[v] = c[k][1]; n[a] = s;
        pos.push(p[0], p[1], p[2]); nor.push(n[0], n[1], n[2]); col.push(shade, shade, shade);
        if (ply && a === thin) uv.push(0.5, 0.5);
        else if (ply) { var up = u === thin ? 0 : 1; uv.push(c[k][1 - up] / 2, (c[k][up] + size[thin] / 2) / 0.5); }
        else if (per) uv.push(c[k][0] / per, c[k][1] / per);
        else uv.push(0.5, 0.5);
      });
    }
    for (var a = 0; a < 3; a++) {
      var u = (a + 1) % 3, v = (a + 2) % 3, x = size[u] / 2, y = size[v] / 2, b = Math.min(0.06, x * 0.3, y * 0.3);
      for (var s = -1; s < 2; s += 2) {
        quad(a, s, u, v, [-x + b, -y + b, x - b, y - b], 1);
        quad(a, s, u, v, [-x, -y, x, -y + b], rim); quad(a, s, u, v, [-x, y - b, x, y], rim);
        quad(a, s, u, v, [-x, -y + b, -x + b, y - b], rim); quad(a, s, u, v, [x - b, -y + b, x, y - b], rim);
      }
    }
    var g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    return g;
  }
  /* 재료 이름 → [무늬, 겹 있음, 무늬 한 칸 cm, 기본 색, 거칠기, 금속] */
  var STUFF = {
    foam_tile: ['foam', 1, 0, '#f4f1ea', 0.85, 0],
    foam: ['foam', 1, 0, '#f4f1ea', 0.85, 0], wetfoam: ['foam', 1, 0, '#dfeaf0', 0.2, 0], sponge: ['sponge', 0, 1.6, '#4a4f56', 0.95, 0],
    felt: ['felt', 0, 3, '#f3f1ea', 1, 0], strap: ['weave', 0, 0.8, '#3a3e45', 0.9, 0], timber: ['wood', 0, 6, '#dcbf8e', 0.7, 0],
    film_bent: ['', 0, 0, '#dcebf2', 0.12, 0], plate: ['', 0, 0, '#d5d9de', 0.55, 0], paper: ['', 0, 0, '#ffffff', 0.9, 0], alu: ['', 0, 0, ALU, 0.36, 0.8], steel: ['', 0, 0, '#d9dde1', 0.25, 0.85], ferrite: ['', 0, 0, '#3a332e', 0.9, 0]
  };
  Object.keys(STUFF).forEach(function (k) {
    MAKERS[k] = function (item, group) {
      var q = STUFF[k], m = new THREE.MeshStandardMaterial({ color: q[3], roughness: q[4], metalness: q[5], vertexColors: true });
      if (q[0]) m.map = tile(q[0]);
      m.userData = { keep: true };
      group.add(new THREE.Mesh(slabGeo([item.sx, item.sy, item.sz], q[1], q[2], k === 'foam_tile' ? 1 : 0.8), m));
    };
  });
  function rod(color, opts, map) {
    return function (item, group) {
      var m = makeStandardMat(color, opts); m.userData = { keep: true }; if (map) m.map = tile(map);
      group.add(new THREE.Mesh(new THREE.CylinderGeometry(item.sx / 2, item.sx / 2, item.sy, item.sx > 2 ? 32 : 12), m));
    };
  }
  MAKERS.skewer = rod('#dcbb82', { roughness: 0.75 }, 'wood');
  MAKERS.hose = rod('#c3d3dc', { transparent: true, opacity: 0.6, roughness: 0.2 });
  MAKERS.disc_steel = rod('#dfe3e7', { metalness: 0.85, roughness: 0.22 });
  MAKERS.rod_plain = rod('#868e96', { roughness: 0.6 });

  /* 휘는 선 · 호스: 꺾이는 점들을 둥글게 이은 관. pts = 물체 가운데에서 잰 점 [x,y,z, x,y,z, …] */
  MAKERS.cord = function (item, group, planes, s) {
    var P = [], out = [], r = s.w / 2, N = s.w > 0.45 ? 10 : 7, i, j, bend = Math.max(s.w * 2.2, s.f || 0);
    for (i = 0; i < s.p.length; i += 3) P.push(new THREE.Vector3(s.p[i], s.p[i + 1], s.p[i + 2]));
    out.push(P[0]);
    for (i = 1; i < P.length - 1; i++) {
      var a = P[i - 1].clone().sub(P[i]), b = P[i + 1].clone().sub(P[i]), t = Math.min(bend, a.length() * 0.48, b.length() * 0.48);
      a = a.normalize().multiplyScalar(t).add(P[i]); b = b.normalize().multiplyScalar(t).add(P[i]);
      for (j = 0; j <= 6; j++) { var k = j / 6; out.push(a.clone().multiplyScalar((1 - k) * (1 - k)).addScaledVector(P[i], 2 * k * (1 - k)).addScaledVector(b, k * k)); }
    }
    out.push(P[P.length - 1]);
    var pos = [], nor = [], idx = [], n = null, last = null;
    out.forEach(function (c, q) {
      var d = (out[q + 1] || c).clone().sub(out[q - 1] || c).normalize();
      if (!n) n = Math.abs(d.y) < 0.9 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(1, 0, 0);
      else n.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(last, d));
      n.addScaledVector(d, -n.dot(d)).normalize(); last = d;
      var m = d.clone().cross(n);
      for (j = 0; j < N; j++) {
        var h = j / N * Math.PI * 2, v = n.clone().multiplyScalar(Math.cos(h)).addScaledVector(m, Math.sin(h));
        pos.push(c.x + v.x * r, c.y + v.y * r, c.z + v.z * r); nor.push(v.x, v.y, v.z);
        if (q) { var A = (q - 1) * N + j, B = (q - 1) * N + (j + 1) % N; idx.push(A, B, A + N, B, B + N, A + N); }
      }
    });
    var g = new THREE.BufferGeometry(); g.setIndex(idx);
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    var mat = makeStandardMat(s.c || '#1b1d21', s.t ? { transparent: true, opacity: s.t, roughness: 0.15 } : { roughness: 0.55 }); mat.userData = { keep: true };
    group.add(new THREE.Mesh(g, mat));
  };

  /* 글자 · 라벨: 위(y+)를 보는 얇은 면. draw(ctx, 폭 px, 높이 px), 1cm = 64px. bg가 없으면 글자만 보여요 */
  function print(group, w, d, x, y, z, draw, bg) {
    var cv = document.createElement('canvas'), k = 64; cv.width = Math.round(w * k); cv.height = Math.round(d * k);
    var g = cv.getContext('2d'); if (bg) { g.fillStyle = bg; g.fillRect(0, 0, cv.width, cv.height); }
    g.textAlign = 'center'; g.textBaseline = 'middle'; draw(g, cv.width, cv.height);
    var t = new THREE.CanvasTexture(cv); t.anisotropy = 4;
    var m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshStandardMaterial({ map: t, roughness: 0.6, alphaTest: bg ? 0 : 0.35 }));
    return put(group, m, x, y, z, -Math.PI / 2);
  }
  function word(g, s, x, y, px, color, rot, font) { g.save(); g.translate(x, y); g.rotate(rot || 0); g.fillStyle = color; g.font = (font || 'bold ') + px + 'px sans-serif'; g.fillText(s, 0, 0); g.restore(); }

  /* ----- 쿨링 키트 JK-A-CH1 (판매자 사진과 책상 위 실물 사진) ----- */
  /* 단면(x · y)을 z로 밀어낸 띠. pts는 [x, y] 목록, th = 두께 */
  function strip(group, pts, th, len, color, opts) {
    var s = new THREE.Shape(), i, L = [], Rr = [];
    pts.forEach(function (p, k) {
      var a = pts[Math.max(0, k - 1)], b = pts[Math.min(pts.length - 1, k + 1)], dx = b[0] - a[0], dy = b[1] - a[1], q = Math.hypot(dx, dy) || 1;
      L.push([p[0] - dy / q * th / 2, p[1] + dx / q * th / 2]); Rr.push([p[0] + dy / q * th / 2, p[1] - dx / q * th / 2]);
    });
    var all = L.concat(Rr.reverse()); s.moveTo(all[0][0], all[0][1]); for (i = 1; i < all.length; i++) s.lineTo(all[i][0], all[i][1]); s.closePath();
    var g = new THREE.ExtrudeGeometry(s, { depth: len, bevelEnabled: false }); g.translate(0, 0, -len / 2);
    group.add(new THREE.Mesh(g, makeStandardMat(color, opts)));
  }
  MAKERS.jk_fins = function (item, group) {                     // 큰 방열판 핀: 물결 모양 22장 + 끝이 안으로 굽은 두꺼운 바깥 핀. 아래(y−)가 바닥판 쪽
    var w = item.sx, h = item.sy, n = 22, i, k, p;
    for (i = 0; i < n; i++) {
      var x = (i - (n - 1) / 2) * (w - 1.1) / (n - 1);
      for (p = [], k = 0; k <= 8; k++) p.push([x + (k ? (k % 2 ? 0.055 : -0.055) : 0), -h / 2 + h * 0.97 * k / 8]);
      strip(group, p, 0.09, item.sz, '#d3d7da', METAL);
    }
    [-1, 1].forEach(function (s) { strip(group, [[s * (w / 2 - 0.1), -h / 2], [s * (w / 2 - 0.1), h / 2 - 0.45], [s * (w / 2 - 0.1), h / 2 - 0.1], [s * (w / 2 - 0.45), h / 2 - 0.1]], 0.2, item.sz, ALU, METAL); });
  };
  MAKERS.jk_base = function (item, group) {                     // 큰 방열판 바닥: 결이 있는 알루미늄 판, 가운데 넓은 띠와 볼트 구멍 2개 (y+가 소자 쪽)
    var w = item.sx, h = item.sy, d = item.sz, y = h / 2;
    put(group, boxMesh(w, h, d, ALU, METAL), 0, 0, 0);
    put(group, boxMesh(w * 0.64, 0.05, d - 0.02, '#dfe2e4', { metalness: 0.75, roughness: 0.25 }), 0, y - 0.015, 0);
    [-1, 1].forEach(function (s) { put(group, boxMesh(0.05, 0.05, d, '#8d9398', METAL), s * w * 0.32, y - 0.01, 0); });
  };
  MAKERS.jk_small = function (item, group) {                    // 작은 방열판: 양 끝이 튀어나온 바닥판 + 곧은 핀 9장(2 · 8번째는 나사 홈) + 볼트. 아래(y−)가 소자 쪽
    var w = item.sx, h = item.sy, d = item.sz, y0 = -h / 2, b = 0.4, i;
    put(group, boxMesh(w, b, d, ALU, METAL), 0, y0 + b / 2, 0);
    for (i = 0; i < 9; i++) {
      var x = -2 + i * 0.5, fh = h - b, slot = i === 1 || i === 7;
      put(group, boxMesh(0.1, slot ? fh - 0.8 : fh, d, '#d8dcdf', METAL), x, y0 + b + (slot ? fh - 0.8 : fh) / 2, 0);
      if (slot) {
        [-0.13, 0.13].forEach(function (k) { put(group, boxMesh(0.08, 0.8, d, '#d8dcdf', METAL), x + k, h / 2 - 0.4, 0); });
        put(group, boxMesh(0.34, 0.08, d, '#d8dcdf', METAL), x, h / 2 - 0.8, 0);
      }
    }
    [-1, 1].forEach(function (s) {
      var bx = s * (w / 2 - 0.5);
      put(group, cylMesh(0.42, 0.42, 0.16, 20, '#f4f4ef', {}), bx, y0 + b + 0.08, 0);
      put(group, cylMesh(0.32, 0.32, 0.26, 6, '#c4c9cd', METAL), bx, y0 + b + 0.29, 0);
      put(group, cylMesh(0.14, 0.14, 0.62, 10, '#b4babf', METAL), bx, y0 + b + 0.36, 0);
    });
  };
  MAKERS.jk_gasket = function (item, group) {                   // 단열 스펀지: 연보라 판, 가운데 4×4 창
    var w = item.sx, h = item.sy, d = item.sz, c = '#dcd6e6', o = { roughness: 0.95 };
    [-1, 1].forEach(function (s) {
      put(group, boxMesh((w - 4) / 2, h, d, c, o), s * (w + 4) / 4, 0, 0);
      put(group, boxMesh(4, h, (d - 4) / 2, c, o), 0, 0, s * (d + 4) / 4);
    });
  };
  function kitFan(item, group, planes, guard) {
    item.kind = 'fan_axial'; buildFan(item, group, planes);
    var y = item.sy / 2, r = item.sx * 0.165, w = item.sx;
    print(group, r * 2, r * 2, 0, item.sy * 0.36 + 0.02, 0, function (g, W, H) {
      g.fillStyle = '#f4f5f6'; g.beginPath(); g.arc(W / 2, H / 2, W * 0.48, 0, 6.3); g.fill();
      g.fillStyle = '#2f86c9'; g.fillRect(W * 0.04, H * 0.42, W * 0.92, H * 0.2);
      word(g, 'DC 12V', W / 2, H * 0.72, W * 0.13, '#333'); g.fillStyle = '#d23b3b'; g.fillRect(W * 0.3, H * 0.2, W * 0.4, H * 0.09);
    });
    [-1, 1].forEach(function (a) { [-1, 1].forEach(function (b) { put(group, cylMesh(w * 0.034, w * 0.034, 0.16, 12, '#24272c', METAL), a * w * 0.435, y + 0.06, b * w * 0.435); }); });
    if (!guard) return;
    for (var i = 0; i < 5; i++) put(group, new THREE.Mesh(new THREE.TorusGeometry(w * (0.12 + i * 0.085), 0.055, 5, 36), makeStandardMat('#d9dde0', METAL)), 0, y + 0.18, 0, Math.PI / 2);
    [-1, 1].forEach(function (s) { put(group, cylMesh(0.055, 0.055, w * 1.23, 6, '#d9dde0', METAL), 0, y + 0.26, 0, 0, s * Math.PI / 4, Math.PI / 2); });
  }
  MAKERS.fan_kit_big = function (item, group, planes) { kitFan(item, group, planes, true); };
  MAKERS.fan_kit_small = function (item, group, planes) { kitFan(item, group, planes, false); };

  /* ----- 220V: 멀티탭 · 플러그 · 어댑터 · 충전기 ----- */
  /* 신성전기산업 NMP-AM0650: 골이 있는 은색 알루미늄 몸통, 회갈색 윗면, 비스듬한 둥근 구 6개, 끝에 투명 덮개를 씌운 주황 스위치.
     s.pitch = 구 간격. x+ 끝이 스위치와 선 쪽 */
  MAKERS.power_strip = function (item, group) {
    var w = item.sx, h = item.sy, d = item.sz, y = h / 2, pitch = (w - 3) / 7, taupe = '#8b847d', cup = '#77716b', i;
    var x = function (k) { return -w / 2 + 1.5 + pitch * (k + 0.5); };
    put(group, boxMesh(w - 1.2, h - 0.35, 0.16, ALU, METAL), 0, -0.17, d / 2 - 0.1); put(group, boxMesh(w - 1.2, h - 0.35, 0.16, ALU, METAL), 0, -0.17, -d / 2 + 0.1);
    put(group, boxMesh(w - 1.2, 0.2, d - 0.2, '#b9bec2', METAL), 0, -y + 0.1, 0);
    for (i = 0; i < 6; i++) [-1, 1].forEach(function (s) { put(group, boxMesh(w - 1.2, 0.2, 0.12, i % 2 ? '#dfe2e4' : '#aeb3b8', METAL), 0, -y + 0.5 + i * (h - 1.1) / 5, s * (d / 2 - 0.03)); });
    [-1, 1].forEach(function (s) { put(group, boxMesh(w - 1.2, 0.28, 0.24, '#d5d9dc', METAL), 0, y - 0.14, s * (d / 2 - 0.12)); put(group, boxMesh(0.6, h, d + 0.06, taupe, {}), s * (w / 2 - 0.3), 0, 0); });
    var face = new THREE.Shape(), fx = w / 2 - 0.6, fz = d / 2 - 0.25;
    face.moveTo(-fx, -fz); face.lineTo(fx, -fz); face.lineTo(fx, fz); face.lineTo(-fx, fz); face.closePath();
    for (i = 0; i < 6; i++) { var hole = new THREE.Path(); hole.absarc(x(i), 0, 1.95, 0, Math.PI * 2, true); face.holes.push(hole); }
    put(group, new THREE.Mesh(new THREE.ShapeGeometry(face, 20), makeStandardMat(taupe, { roughness: 0.6 })), 0, y - 0.03, 0, -Math.PI / 2);
    for (i = 0; i <= 7; i++) put(group, boxMesh(0.05, 0.05, d - 0.5, '#4d4843', {}), -w / 2 + 1.5 + pitch * i, y - 0.03, 0);
    for (i = 0; i < 6; i++) {
      put(group, new THREE.Mesh(new THREE.CylinderGeometry(1.95, 1.9, 1.5, 28, 1, true), makeStandardMat(cup, {})), x(i), y - 0.78, 0);
      put(group, cylMesh(1.9, 1.9, 0.05, 28, cup, {}), x(i), y - 1.5, 0);
      [-1, 1].forEach(function (s) {                             // 핀 구멍(짙은 초록 막음판)과 황동 접지 집게는 45° 비스듬해요
        put(group, cylMesh(0.27, 0.27, 0.06, 14, '#1d3d33', {}), x(i) + s * 0.67, y - 1.46, s * 0.67);
        put(group, boxMesh(0.3, 0.9, 0.42, '#c8a24a', GOLD), x(i) + s * 1.27, y - 0.75, -s * 1.27, 0, Math.PI / 4);
      });
    }
    put(group, boxMesh(pitch * 0.8, 0.08, d - 1.2, '#5b554f', {}), x(6), y, 0);
    put(group, boxMesh(pitch * 0.5, 0.3, d * 0.42, '#f0741c', { emissive: '#7a2c00', roughness: 0.35 }), x(6), y + 0.12, 0, 0, 0, 0.1);
    put(group, boxMesh(pitch * 0.74, 0.5, d - 1.5, '#fff2e6', { transparent: true, opacity: 0.28, roughness: 0.08 }), x(6), y + 0.22, 0);
    put(group, boxMesh(0.12, 0.9, d * 0.8, '#d5d9dc', METAL), -w / 2 - 0.06, -y + 0.5, 0); put(group, boxMesh(1.1, 0.12, d * 0.8, '#d5d9dc', METAL), -w / 2 - 0.55, -y + 0.06, 0);
    relief(group, w / 2, 0, 0, 1, 0.5, 1.7);
  };
  /* 선이 나오는 자리의 주름 고무. dir = x 방향(±1) */
  function relief(group, x, y, z, dir, r, len) {
    for (var i = 0; i < 5; i++) {
      var q = r * (1 - i * 0.09);
      put(group, cylMesh(q, q, len / 5 * 0.72, 14, '#17191c', RUBBER), x + dir * len * (i + 0.4) / 5, y, z, 0, 0, Math.PI / 2);
    }
    put(group, cylMesh(r * 0.55, r * 0.55, len, 12, '#17191c', RUBBER), x + dir * len / 2, y, z, 0, 0, Math.PI / 2);
  }
  MAKERS.mains_plug = function (item, group) {                  // 접지형 둥근 플러그: 선이 옆(z+)으로 나감
    var r = item.sx / 2, h = item.sy, k = new THREE.Group();
    put(group, cylMesh(r, r, h * 0.45, 30, '#17191c', { roughness: 0.55 }), 0, -h * 0.275, 0);
    put(group, cylMesh(r * 0.62, r * 0.98, h * 0.5, 30, '#1c1e22', { roughness: 0.55 }), 0, h * 0.2, 0);
    put(group, boxMesh(1.25, h * 0.5, r * 0.95, '#1c1e22', { roughness: 0.55 }), 0, h * 0.12, r * 0.55);
    relief(k, 0, 0, 0, 1, 0.5, 1.5); k.rotation.y = -Math.PI / 2; k.position.set(0, h * 0.12, r); group.add(k);
  };
  function screws(group, w, d, y) { [-1, 1].forEach(function (a) { [-1, 1].forEach(function (b) { put(group, cylMesh(0.2, 0.2, 0.03, 12, '#0c0d0f', METAL), a * (w / 2 - 0.55), y, b * (d / 2 - 0.55)); }); }); }
  MAKERS.brick_10a = function (item, group) {                   // 12V 10A: 가운데 비스듬한 골무늬, 초록 표시등, 한쪽은 3핀 입력 구멍 + C13 플러그, 반대쪽은 DC선. x− = 220V 쪽
    var w = item.sx, h = item.sy, d = item.sz, y = h / 2, i, c = '#1b1d20';
    put(group, boxMesh(w, h - 0.3, d - 0.3, c, { roughness: 0.42 }), 0, 0, 0); put(group, boxMesh(w - 0.3, h, d - 0.5, c, { roughness: 0.42 }), 0, 0, 0); put(group, boxMesh(w - 0.3, h - 0.5, d, c, { roughness: 0.42 }), 0, 0, 0);
    for (i = 0; i < 15; i++) put(group, boxMesh(0.14, 0.06, d * 1.02, i % 2 ? '#33363b' : '#0f1012', { roughness: 0.42 }), -w * 0.02 + (i - 7) * 0.42, y + 0.005, 0, 0, 0.42);
    put(group, boxMesh(0.4, 0.05, 0.16, '#37d67a', { emissive: '#1e9e54' }), w * 0.42, y + 0.02, d * 0.22);
    put(group, boxMesh(0.12, 2.2, 2.9, '#08090a', {}), -w / 2, 0, 0);
    put(group, boxMesh(2.6, 1.7, 2.4, '#17191c', { roughness: 0.6 }), -w / 2 - 1.3, 0, 0); relief(group, -w / 2 - 2.5, 0, 0, -1, 0.5, 1.2);
    relief(group, w / 2, 0, 0, 1, 0.38, 1);
  };
  MAKERS.brick_5a = function (item, group) {                    // 12V 5A (DS651205C): 우둘투둘한 검은 몸통, 큰 흰 라벨, 모서리 나사, 양 끝에서 선
    var w = item.sx, h = item.sy, d = item.sz, y = h / 2, c = '#1a1b1d';
    put(group, boxMesh(w, h - 0.2, d - 0.2, c, { roughness: 0.8 }), 0, 0, 0); put(group, boxMesh(w - 0.25, h, d - 0.25, c, { roughness: 0.8 }), 0, 0, 0); put(group, boxMesh(w - 0.2, h - 0.2, d, c, { roughness: 0.8 }), 0, 0, 0);
    screws(group, w, d, y);
    print(group, w * 0.64, d * 0.74, -w * 0.02, y + 0.012, 0, function (g, W, H) {
      word(g, 'MH', W * 0.09, H / 2, H * 0.3, '#222', -Math.PI / 2, '500 '); word(g, 'AC/DC ADAPTER', W * 0.2, H / 2, H * 0.08, '#222', -Math.PI / 2, '');
      g.strokeStyle = '#333'; g.lineWidth = 2; g.strokeRect(W * 0.25, H * 0.05, W * 0.55, H * 0.9);
      word(g, 'DC 12V 5A', W * 0.45, H / 2, H * 0.12, '#111', -Math.PI / 2); word(g, 'DS651205C', W * 0.34, H / 2, H * 0.1, '#111', -Math.PI / 2);
      for (var i = 0; i < 6; i++) { g.fillStyle = '#777'; g.fillRect(W * (0.54 + i * 0.04), H * 0.12, 2, H * (0.6 + (i % 3) * 0.08)); }
      word(g, 'MADE IN KOREA', W * 0.9, H / 2, H * 0.08, '#222', -Math.PI / 2);
    }, '#f4f4f2');
    relief(group, -w / 2, 0, 0, -1, 0.42, 1.3); relief(group, w / 2, 0, 0, 1, 0.36, 1.1);
  };
  function rounded(w, d, r) {
    var s = new THREE.Shape(), a = w / 2, b = d / 2;
    s.moveTo(-a + r, -b); s.lineTo(a - r, -b); s.quadraticCurveTo(a, -b, a, -b + r); s.lineTo(a, b - r); s.quadraticCurveTo(a, b, a - r, b); s.lineTo(-a + r, b); s.quadraticCurveTo(-a, b, -a, b - r); s.lineTo(-a, -b + r); s.quadraticCurveTo(-a, -b, -a + r, -b);
    return s;
  }
  function pill(group, w, d, h, r, y, color, opts) {             // 모서리가 둥근 기둥 (아랫면 높이 y)
    var g = new THREE.ExtrudeGeometry(rounded(w, d, r), { depth: h, bevelEnabled: false, curveSegments: 6 }); g.rotateX(-Math.PI / 2);
    return put(group, new THREE.Mesh(g, makeStandardMat(color, opts)), 0, y, 0);
  }
  MAKERS.cok2310 = function (item, group) {                     // COK-2310: 납작한 흰 몸통, 빨간 윗면에 USB-A 두 개, 아래는 한 단 좁음. 핀 방향을 따라 45°
    var h = item.sy, k = new THREE.Group(), y = h / 2;
    pill(k, 3.0, 1.7, h * 0.26, 0.6, -y, '#ececea', { roughness: 0.4 }); pill(k, 3.9, 2.1, h * 0.7, 0.9, -y + h * 0.26, '#f3f3f1', { roughness: 0.4 });
    pill(k, 3.7, 1.9, 0.06, 0.85, y - h * 0.04, '#a5202c', { roughness: 0.5 });
    [-0.85, 0.85].forEach(function (x) { put(k, boxMesh(1.35, 0.06, 0.6, '#c9cdd1', METAL), x, y - h * 0.04 + 0.05, 0); put(k, boxMesh(1.2, 0.06, 0.45, '#15171a', {}), x, y - h * 0.04 + 0.06, 0); });
    put(k, boxMesh(1.25, 1.5, 0.55, '#e8e8e6', {}), -0.85, y + 0.7, 0);
    k.rotation.y = -Math.PI / 4; group.add(k);
  };
  MAKERS.srm05020 = function (item, group) {                    // SRM05020: 실물을 못 봐서 검은 상자 모양만, 핀 방향을 따라 45°
    var h = item.sy, k = new THREE.Group();
    pill(k, 3.4, 2.5, h, 0.4, -h / 2, '#1e2023', { roughness: 0.6 }); relief(k, 1.7, h * 0.2, 0, 1, 0.3, 0.9);
    k.rotation.y = -Math.PI / 4; group.add(k);
  };
  MAKERS.wt_5v3a = function (item, group) {                     // W&T-AD36B050300H: 눕는 검은 몸통, 핀 쪽이 날개처럼 넓고 반대 끝에서 선. x− = 핀 쪽
    var w = item.sx, h = item.sy, d = item.sz, k = new THREE.Group();
    put(group, boxMesh(w, h - 0.3, d * 0.86, '#1b1c1f', { roughness: 0.75 }), 0, 0.1, 0); put(group, boxMesh(w - 0.3, h, d * 0.8, '#1b1c1f', { roughness: 0.75 }), 0, 0, 0);
    put(group, boxMesh(1.7, h * 0.5, d, '#222327', { roughness: 0.7 }), -w / 2 + 1.1, -h * 0.25, 0);
    print(group, w * 0.7, d * 0.7, w * 0.06, h / 2 + 0.012, 0, function (g, W, H) { word(g, 'W&t', W * 0.14, H / 2, H * 0.24, '#8f949a', -Math.PI / 2); word(g, '5V  3A', W * 0.38, H / 2, H * 0.17, '#8f949a', -Math.PI / 2); word(g, 'W&T-AD36B050300H', W * 0.6, H / 2, H * 0.09, '#8f949a', -Math.PI / 2); });
    relief(group, w / 2, 0, 0, 1, 0.34, 1.1);
  };

  /* ----- 사진으로 확인한 작은 기판 ----- */
  function jst(group, x, y, z) {                                // 크림색 3핀 JST 소켓 (x−로 꽂음)
    put(group, boxMesh(0.62, 0.58, 0.14, '#efe6cf', {}), x, y + 0.29, 0.36 + z); put(group, boxMesh(0.62, 0.58, 0.14, '#efe6cf', {}), x, y + 0.29, -0.36 + z);
    put(group, boxMesh(0.62, 0.1, 0.8, '#efe6cf', {}), x, y + 0.05, z); put(group, boxMesh(0.14, 0.58, 0.8, '#e6dcc2', {}), x + 0.26, y + 0.29, z);
    [-0.2, 0, 0.2].forEach(function (k) { put(group, boxMesh(0.4, 0.05, 0.05, '#dfe3e6', METAL), x, y + 0.3, z + k); });
  }
  function yfBoard(item, group, draw) {                         // YFROBOT 남색 기판 + 왼쪽 JST + 왼쪽 위아래 구멍
    var w = item.sx, d = item.sz, t = 0.16, y = -item.sy / 2 + t;
    put(group, boxMesh(w, t, d, '#1d3f8f', { roughness: 0.4 }), 0, y - t / 2, 0);
    [-1, 1].forEach(function (s) { put(group, cylMesh(0.24, 0.24, t + 0.02, 18, '#d8c27a', GOLD), -w / 2 + 0.32, y - t / 2, s * (d / 2 - 0.32)); put(group, cylMesh(0.15, 0.15, t + 0.04, 14, '#e9ecef', {}), -w / 2 + 0.32, y - t / 2, s * (d / 2 - 0.32)); });
    jst(group, -w / 2 + 0.45, y, 0);
    print(group, w, d, 0, y + 0.01, 0, draw);
    return y;
  }
  MAKERS.button_a2 = function (item, group) {                   // Sensor Module A2: 검은 네모 스위치 + 크고 둥근 빨간 누름 단추
    var h = item.sy, x = item.sx * 0.1, y = yfBoard(item, group, function (g, W, H) { word(g, 'Sensor Module A2', W * 0.56, H * 0.08, H * 0.085, '#fff'); word(g, '© YFROBOT', W * 0.6, H * 0.93, H * 0.08, '#fff'); word(g, 'G V S', W * 0.3, H * 0.5, H * 0.09, '#fff', Math.PI / 2); });
    put(group, boxMesh(1.2, 0.36, 1.2, '#17181b', {}), x + 0.15, y + 0.18, 0);
    put(group, cylMesh(0.65, 0.65, h / 2 - y - 0.36, 30, '#c9252d', { roughness: 0.32 }), x + 0.15, (h / 2 + y + 0.36) / 2, 0);
  };
  MAKERS.rgbled_yf = function (item, group) {                   // RGBLED Module: 오른쪽 흰 5050 LED. 황색광으로 켜진 모습
    var x = item.sx * 0.24, y = yfBoard(item, group, function (g, W, H) { word(g, 'RGBLED Module', W * 0.55, H * 0.1, H * 0.09, '#fff'); word(g, '© YFROBOT', W * 0.55, H * 0.92, H * 0.08, '#fff'); });
    put(group, boxMesh(0.55, 0.16, 0.55, '#fff3d6', { emissive: '#ffb000' }), x, y + 0.08, 0);
    put(group, cylMesh(0.2, 0.2, 0.05, 20, '#ffb000', { emissive: '#ffb000' }), x, y + 0.18, 0);
    [[0.5, 0.45], [0.75, 0.25], [1.05, 0.12]].forEach(function (g) { put(group, new THREE.Mesh(new THREE.SphereGeometry(g[0], 20, 12), new THREE.MeshBasicMaterial({ color: '#ffae00', transparent: true, opacity: g[1], depthWrite: false })), x, y + 0.2, 0); });
  };
  MAKERS.aod4184 = function (item, group) {                     // AOD4184: 검은 기판, 파란 3칸 나사 단자(부하 쪽 x+), 가운데 납작한 FET, 신호 쪽 IC와 핀
    var w = item.sx, h = item.sy, d = item.sz, t = 0.16, y = -h / 2 + t, i;
    put(group, boxMesh(w, t, d, '#17191b', { roughness: 0.4 }), 0, y - t / 2, 0);
    put(group, boxMesh(0.75, 0.95, d - 0.12, '#2b6cc4', {}), w / 2 - 0.42, y + 0.475, 0);
    for (i = -1; i < 2; i++) { put(group, cylMesh(0.19, 0.19, 0.05, 14, '#cfd3d6', METAL), w / 2 - 0.45, y + 0.96, i * 0.5); put(group, boxMesh(0.05, 0.04, 0.3, '#6b7176', {}), w / 2 - 0.45, y + 1.0, i * 0.5); put(group, boxMesh(0.05, 0.36, 0.36, '#11233f', {}), w / 2 - 0.03, y + 0.36, i * 0.5); }
    put(group, boxMesh(0.66, 0.05, 0.62, '#c9cdd0', METAL), 0.42, y + 0.03, 0); put(group, boxMesh(0.6, 0.22, 0.64, '#0d0e10', {}), 0.12, y + 0.12, 0);
    put(group, boxMesh(0.42, 0.18, 0.5, '#0d0e10', {}), -0.75, y + 0.1, 0.28); for (i = 0; i < 4; i++) put(group, boxMesh(0.66, 0.04, 0.05, '#c9cdd0', METAL), -0.75, y + 0.03, 0.1 + i * 0.12);
    [[-0.75, -0.42], [-0.35, -0.55], [-0.3, 0.6]].forEach(function (p) { put(group, boxMesh(0.2, 0.07, 0.12, '#2c2f33', {}), p[0], y + 0.04, p[1]); });
    put(group, boxMesh(0.25, 0.25, 0.5, '#0d0e10', {}), -w / 2 + 0.2, y + 0.125, 0); [-0.127, 0.127].forEach(function (z) { put(group, boxMesh(0.06, 0.85, 0.06, '#d9b65a', GOLD), -w / 2 + 0.2, y + 0.45, z); });
    [-1, 1].forEach(function (s) { put(group, cylMesh(0.15, 0.15, t + 0.03, 14, '#d5d7d9', {}), -w / 2 + 0.24, y - t / 2, s * (d / 2 - 0.24)); });
    print(group, w, d, 0, y + 0.01, 0, function (g, W, H) { word(g, 'PWM', W * 0.2, H * 0.24, H * 0.12, '#fff', Math.PI / 2); word(g, 'GND', W * 0.2, H * 0.76, H * 0.12, '#fff', Math.PI / 2); word(g, 'LOAD', W * 0.68, H * 0.5, H * 0.12, '#fff', Math.PI / 2); word(g, '+', W * 0.7, H * 0.12, H * 0.16, '#fff'); word(g, '−', W * 0.7, H * 0.88, H * 0.16, '#fff'); });
  };
  MAKERS.sf006c = function (item, group, planes) {              // SF006C: 흰 몸통, 짙은 라벨에 노란 글자, 검은 축
    var w = item.sx, h = item.sy, d = item.sz, c = '#f2f2ef', o = { roughness: 0.42 };
    put(group, boxMesh(w, h * 0.76, d, c, o), 0, -h * 0.08, 0); addEdges(group, new THREE.BoxGeometry(w, h * 0.76, d), '#9a9a94', 0.5, 25, planes); group.children[group.children.length - 1].position.y = -h * 0.08;
    put(group, boxMesh(w * 1.32, h * 0.1, d, '#e9e9e5', o), 0, h * 0.16, 0);
    [-1, 1].forEach(function (s) { put(group, cylMesh(0.13, 0.13, h * 0.1 + 0.03, 12, '#3a3d42', {}), s * w * 0.59, h * 0.16, 0); });
    var lab = new THREE.Group(); print(lab, w * 0.86, h * 0.52, 0, 0, 0, function (g, W, H) { g.fillStyle = '#e7b32c'; g.fillRect(0, H * 0.7, W, H * 0.3); word(g, 'Clutch Gear', W / 2, H * 0.36, H * 0.24, '#f0c040'); word(g, 'SunFounder', W / 2, H * 0.85, H * 0.18, '#2b2d30'); }, '#3a3d42');
    lab.rotation.x = Math.PI / 2; lab.position.set(0, -h * 0.12, d / 2 + 0.02); group.add(lab);
    put(group, cylMesh(d * 0.36, d * 0.4, h * 0.18, 18, '#ecece8', o), w * 0.22, h * 0.36, 0); put(group, cylMesh(d * 0.16, d * 0.16, h * 0.1, 14, '#1d1f22', {}), w * 0.22, h * 0.45, 0);
    put(group, boxMesh(w * 0.74, h * 0.09, d * 0.28, '#fbfbf9', o), w * 0.44, h * 0.46, 0);
    ['#6b4423', '#c92a2a', '#e8811c'].forEach(function (q, i) { put(group, cylMesh(0.06, 0.06, 0.8, 8, q, {}), -w / 2 - 0.35, -h * 0.36, (i - 1) * 0.13, 0, 0, Math.PI / 2); });
  };
  MAKERS.bottle = function (item, group) {                      // 투명 생수병: 허리 골, 좁은 목, 뚜껑
    var r = item.sx / 2, h = item.sy, y = -h / 2, V2 = function (a, b) { return new THREE.Vector2(a * r, y + b * h); };
    var prof = [[0, 0.012], [0.8, 0], [0.97, 0.03]]; for (var i = 0; i < 6; i++) prof.push([1, 0.08 + i * 0.09], [0.93, 0.125 + i * 0.09]);
    prof = prof.concat([[1, 0.63], [0.98, 0.7], [0.75, 0.8], [0.42, 0.89], [0.4, 0.94]]);
    group.add(new THREE.Mesh(new THREE.LatheGeometry(prof.map(function (p) { return V2(p[0], p[1]); }), 28), makeStandardMat('#d6ecf7', { transparent: true, opacity: 0.32, roughness: 0.08 })));
    put(group, cylMesh(r * 0.46, r * 0.46, h * 0.06, 24, '#f3f5f7', {}), 0, h * 0.46, 0);
  };

  /* ---------- 실제 크기 사람 감지 공간 (30-2) ----------
     카메라 · 렌즈 · 파이 5 · 쿨러 · NPU 보드의 크기는 제조사 도면과 판매 페이지 값이고, 안쪽 작은 조각의 자리는 사진을 보고 맞췄어요.
     스탠드 · 볼헤드 · 벽 · 문 · 사람은 어떤 제품인지 정하지 않아 흔한 모양으로 그렸어요 (추정). */
  var SATIN_BLACK = { metalness: 0.15, roughness: 0.5 };
  function turned(r, h, n, bump, holeR) {                       // 둘레가 물결 모양인 고리 (손으로 돌리는 링). 축은 z
    var s = new THREE.Shape(), i, N = n * 6;
    for (i = 0; i <= N; i++) { var a = i / N * Math.PI * 2, q = r - bump * (0.5 + 0.5 * Math.cos(a * n)); s[i ? 'lineTo' : 'moveTo'](Math.cos(a) * q, Math.sin(a) * q); }
    if (holeR) { var k = new THREE.Path(); k.absarc(0, 0, holeR, 0, Math.PI * 2, true); s.holes.push(k); }
    var g = new THREE.ExtrudeGeometry(s, { depth: h, bevelEnabled: false, curveSegments: 32 }); g.translate(0, 0, -h / 2); return g;
  }
  function rounded(w, h, r, holes, cuts) {                       // 모서리가 둥근 판 모양 (가운데가 0). cuts = 바깥 선을 직접 줄 때
    var s = new THREE.Shape(), a = w / 2, b = h / 2;
    if (cuts) cuts.forEach(function (p, i) { s[i ? 'lineTo' : 'moveTo'](p[0], p[1]); });
    else { s.moveTo(-a + r, -b); s.lineTo(a - r, -b); s.absarc(a - r, -b + r, r, -Math.PI / 2, 0); s.lineTo(a, b - r); s.absarc(a - r, b - r, r, 0, Math.PI / 2); s.lineTo(-a + r, b); s.absarc(-a + r, b - r, r, Math.PI / 2, Math.PI); s.lineTo(-a, -b + r); s.absarc(-a + r, -b + r, r, Math.PI, Math.PI * 1.5); }
    (holes || []).forEach(function (p) { var k = new THREE.Path(); k.absarc(p[0], p[1], p[2], 0, Math.PI * 2, true); s.holes.push(k); });
    return s;
  }
  function slab(group, shape, t, color, opts, x, y, z, flat) {    // 판 모양을 두께 t로. flat이면 눕혀서 (y가 두께, 모양의 y는 −z)
    var g = new THREE.ExtrudeGeometry(shape, { depth: t, bevelEnabled: false, curveSegments: 12 }); g.translate(0, 0, -t / 2);
    return put(group, new THREE.Mesh(g, makeStandardMat(color, opts)), x, y, z, flat ? -Math.PI / 2 : 0);
  }
  function limb(group, a, b, ra, rb, color, opts) {             // 두 점을 잇는 둥근 팔다리
    var A = new THREE.Vector3().fromArray(a), B = new THREE.Vector3().fromArray(b), d = B.clone().sub(A), m = new THREE.Mesh(new THREE.CylinderGeometry(rb, ra, d.length(), 22, 1, true), makeStandardMat(color, opts));
    m.position.copy(A).addScaledVector(d, 0.5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize()); group.add(m);
    [[A, ra], [B, rb]].forEach(function (p) { var s = new THREE.Mesh(new THREE.SphereGeometry(p[1], 22, 14), makeStandardMat(color, opts)); s.position.copy(p[0]); group.add(s); });
  }
  function lathe(group, pts, sz, color, opts, x, y, z) {          // [반지름, 높이] 목록을 돌린 몸통. sz = 앞뒤로 눌린 정도
    var V = pts.map(function (p) { return new THREE.Vector2(p[0], p[1]); });
    var g = new THREE.LatheGeometry(new THREE.SplineCurve(V).getPoints(pts.length * 4).map(function (p) { p.x = Math.max(0.01, p.x); return p; }), 36); g.scale(1, 1, sz);
    return put(group, new THREE.Mesh(g, makeStandardMat(color, Object.assign({ side: THREE.DoubleSide }, opts))), x, y, z);
  }

  /* HQ 카메라 (IMX477) + CS 6mm 렌즈. 앞이 z+, 물체 가운데는 전체를 감싸는 상자의 가운데예요.
     HQ 카메라 기계 도면 (mm): 기판 38 × 38 × 1.4, 구멍 Ø2.5가 모서리에서 4, 하우징 깊이 10.35, 초점 링 Ø36 × 1.2, 삼각대 블록 폭 13.97 · 깊이 12.04, 리본 단자 두께 2.75.
     렌즈 Ø30 × 34 가운데 4는 마운트 안에 들어가요. 렌즈가 CS라 C-CS 어댑터(Ø30.75 × 5.8)는 그리지 않았어요. */
  MAKERS.hq_camera_6mm = function (item, group) {
    var g = new THREE.Group(), i; g.position.set(0, 0.44, -2.01); group.add(g);
    slab(g, rounded(3.8, 3.8, 0.12, [[-1.5, -1.5, 0.125], [1.5, -1.5, 0.125], [-1.5, 1.5, 0.125], [1.5, 1.5, 0.125]]), 0.14, '#16803f', { roughness: 0.42 }, 0, 0, 0.07);
    [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(function (p) { [0.145, -0.005].forEach(function (z) { slab(g, rounded(0.54, 0.54, 0.269, [[0, 0, 0.125]]), 0.012, '#d9b65a', GOLD, p[0] * 1.5, p[1] * 1.5, z); }); });
    /* 뒷면: 리본 단자 + 작은 부품 + 글자 */
    put(g, boxMesh(2.1, 0.57, 0.2, '#e9e4d8', { roughness: 0.6 }), 0, -1.6, -0.1); put(g, boxMesh(2.2, 0.2, 0.26, '#17181b', {}), 0, -1.8, -0.13);
    [[-0.9, 0.6, 0.5, 0.5], [0.7, 0.9, 0.42, 0.42], [0.2, 0.1, 0.3, 0.2], [-0.4, -0.5, 0.2, 0.3], [1.1, -0.1, 0.18, 0.3], [0.9, -0.8, 0.3, 0.18], [-1.1, -0.6, 0.18, 0.3]].forEach(function (p) { put(g, boxMesh(p[2], p[3], 0.07, '#17181b', {}), p[0], p[1], -0.035); });
    var back = new THREE.Group(); print(back, 2.6, 0.5, 0, 0, 0, function (c, W, H) { word(c, 'Raspberry Pi', W / 2, H * 0.3, H * 0.34, '#fff'); word(c, 'High Quality Camera', W / 2, H * 0.72, H * 0.3, '#fff'); });
    back.rotation.set(-Math.PI / 2, Math.PI, 0); back.position.set(0, 1.45, -0.012); g.add(back);
    /* 검은 금속 하우징: 몸통 · 위 조임 블록(가운데 틈 0.8mm) · 아래 삼각대 블록 */
    put(g, cylMesh(1.72, 1.72, 1.035, 48, '#1b1c1f', SATIN_BLACK), 0, 0, 0.657, Math.PI / 2);
    [-1, 1].forEach(function (s) { put(g, boxMesh(0.468, 0.62, 0.502, '#1b1c1f', SATIN_BLACK), s * 0.274, 1.85, 0.924); });
    put(g, cylMesh(0.14, 0.14, 1.12, 16, '#2c2e32', METAL), 0, 1.96, 0.924, 0, 0, Math.PI / 2);
    slab(g, rounded(0, 0, 0, null, [[-1.2, -1.2], [-1.1, -2.0], [-0.7, -2.3], [-0.7, -3.04], [0.7, -3.04], [0.7, -2.3], [1.1, -2.0], [1.2, -1.2]]), 1.204, '#1b1c1f', SATIN_BLACK, 0, 0, 0.6);
    put(g, cylMesh(0.32, 0.32, 0.05, 20, '#08090a', {}), 0, -3.03, 0.6);                       // 1/4인치 나사 구멍
    put(g, boxMesh(0.16, 0.16, 0.05, '#c7ccd1', METAL), 0.95, -1.6, 1.2);
    put(g, new THREE.Mesh(turned(1.8, 0.12, 40, 0.07, 1.25), makeStandardMat('#232529', SATIN_BLACK)), 0, 0, 1.235);
    /* 렌즈: 물결 링 → 초점 링(NEAR · FAR) → 조리개 링(OPEN · CLOSE) → 앞 테 */
    var z0 = 1.295;
    put(g, new THREE.Mesh(turned(1.42, 0.55, 44, 0.05), makeStandardMat('#26282c', SATIN_BLACK)), 0, 0, z0 + 0.275);
    [[1.5, 0.55, 1.25, '#15161a'], [1.45, 1.25, 1.31, '#08090a'], [1.5, 1.31, 1.95, '#17181c'], [1.45, 1.95, 2.01, '#08090a']].forEach(function (p) { put(g, cylMesh(p[0], p[0], p[2] - p[1], 48, p[3], SATIN_BLACK), 0, 0, z0 + (p[1] + p[2]) / 2, Math.PI / 2); });
    lathe(g, [[1.5, 0], [1.5, 0.3], [1.5, 0.6], [1.5, 0.93], [1.45, 0.99]], 1, '#15161a', SATIN_BLACK, 0, 0, z0 + 2.01).rotation.x = Math.PI / 2;
    for (i = 0; i < 20; i++) { var a = i / 20 * Math.PI * 2; if (i % 10 < 7) put(g, boxMesh(0.1, 0.06, 0.5, '#26282c', {}), Math.cos(a) * 1.5, Math.sin(a) * 1.5, z0 + 1.63, 0, 0, a + Math.PI / 2); }
    [[0.25, 0.9], [-0.35, 1.63]].forEach(function (p) {          // 잠금 나사 2개
      var q = new THREE.Group(); put(q, cylMesh(0.09, 0.09, 0.3, 12, '#c4c9ce', METAL), 0, 1.6, 0); put(q, new THREE.Mesh(turned(0.17, 0.5, 16, 0.025), makeStandardMat('#b4b9be', METAL)), 0, 1.98, 0, Math.PI / 2); q.rotation.z = p[0]; q.position.z = z0 + p[1]; g.add(q);
    });
    [['FAR ◁ ▷ NEAR', 0.9], ['CLOSE ◁ ▷ OPEN', 1.63]].forEach(function (p) { var q = new THREE.Group(); print(q, 1.5, 0.26, 0, 1.515, 0, function (c, W, H) { word(c, p[0], W / 2, H / 2, H * 0.72, '#f1f3f5'); }); q.rotation.z = -0.55; q.position.z = z0 + p[1]; g.add(q); });
    slab(g, rounded(2.9, 2.9, 1.449, [[0, 0, 0.98]]), 0.03, '#1b1c20', { roughness: 0.45 }, 0, 0, z0 + 2.985);
    var face = new THREE.Group(); print(face, 2.9, 2.9, 0, 0, 0, function (c, W) {
      var t = 'CCTV LENS   6mm  1:1.2  1/2"   ', n = t.length; for (var j = 0; j < n; j++) { var b = j / n * Math.PI * 2 - Math.PI * 0.75; word(c, t[j], W / 2 + Math.cos(b) * W * 0.415, W / 2 + Math.sin(b) * W * 0.415, W * 0.085, '#eef1f4', b + Math.PI / 2); }
    }); face.rotation.x = Math.PI / 2; face.position.z = z0 + 3.003; g.add(face);
    var cone = new THREE.Mesh(new THREE.CylinderGeometry(0.98, 0.72, 0.5, 40, 1, true), makeStandardMat('#101114', { side: THREE.DoubleSide, roughness: 0.7 })); put(g, cone, 0, 0, z0 + 2.74, Math.PI / 2);
    var glass = new THREE.SphereGeometry(1.1, 32, 10, 0, Math.PI * 2, 0, 0.72); put(g, new THREE.Mesh(glass, makeStandardMat('#2b1d4f', { metalness: 0.2, roughness: 0.06 })), 0, 0, z0 + 1.66, Math.PI / 2);
    [[0.3, 0.3, 0.2, '#7f6ad0'], [-0.22, -0.28, 0.11, '#3f7fa8']].forEach(function (p) { put(g, new THREE.Mesh(new THREE.CircleGeometry(p[2], 20), makeStandardMat(p[3], { transparent: true, opacity: 0.55, roughness: 0.1 })), p[0], p[1], z0 + 2.74); });
  };

  /* 라즈베리파이 5 + 액티브 쿨러 + NPU 보드 (HAT+ 규격). 부품 면이 y+, GPIO가 z−, HDMI와 카메라 단자가 z+, USB가 x+.
     기판 85 × 56, 쿨러 63.5 × 42.5 × 13.7, NPU 보드 65 × 56.5와 받침 16은 공개 값. 파란 방열판의 높이 0.8은 추정. */
  MAKERS.pi5_npu = function (item, group) {
    var y0 = -item.sy / 2 + 0.25, y1 = y0 + 0.16, y2 = y1 + 1.6, y3 = y2 + 0.16, i, holes = [[-3.9, -2.45], [1.9, -2.45], [-3.9, 2.45], [1.9, 2.45]], SIL = { metalness: 0.84, roughness: 0.24 };
    var hole = holes.map(function (p) { return [p[0], -p[1], 0.135]; }), bit = function (w, h, d, c, x, y, z, o) { return put(group, boxMesh(w, h, d, c, o || {}), x, y, z); };
    slab(group, rounded(8.5, 5.6, 0.3, hole), 0.16, '#1f7a42', { roughness: 0.42 }, 0, (y0 + y1) / 2, 0, true);
    print(group, 1.7, 0.9, 3.0, y1 + 0.012, 0.9, function (g, W, H) { word(g, 'Raspberry Pi 5', W / 2, H * 0.3, H * 0.26, '#fff'); });
    holes.forEach(function (p) { put(group, cylMesh(0.25, 0.25, 0.25, 6, '#c8a24a', GOLD), p[0], y0 - 0.125, p[1]); });
    bit(1.2, 0.14, 1.1, '#c9ced3', -2.5, y0 - 0.08, 0.1, SIL);                                                       // microSD 자리
    /* 오른쪽 끝: USB 2.0 · USB 3.0 · 이더넷 (HDMI 쪽이 이더넷) */
    [[-1.9, '#17181b'], [-0.11, '#1c6fd1']].forEach(function (u) { bit(1.75, 1.6, 1.32, '#cfd4d9', 3.6, y1 + 0.8, u[0], SIL); [0.42, 1.15].forEach(function (h) { bit(0.1, 0.5, 1.06, '#0c0e11', 4.45, y1 + h, u[0]); bit(0.12, 0.17, 0.9, u[1], 4.46, y1 + h + 0.08, u[0]); }); });
    bit(2.12, 1.35, 1.6, '#cfd4d9', 3.42, y1 + 0.675, 1.78, SIL); bit(0.1, 0.9, 1.15, '#0c0e11', 4.46, y1 + 0.6, 1.78);
    /* 아래 끝: USB-C · 마이크로 HDMI 2개 · 카메라/디스플레이 단자 2개 */
    bit(0.9, 0.32, 0.75, '#cfd4d9', -3.13, y1 + 0.16, 2.55, SIL); bit(0.66, 0.16, 0.05, '#0c0e11', -3.13, y1 + 0.16, 2.94);
    [-1.67, -0.33].forEach(function (x) { bit(0.72, 0.34, 0.78, '#cfd4d9', x, y1 + 0.17, 2.52, SIL); bit(0.56, 0.16, 0.05, '#0c0e11', x, y1 + 0.17, 2.92); });
    [0.6, 1.15].forEach(function (x) { bit(0.26, 0.42, 1.5, '#efe9db', x, y1 + 0.21, 1.9); bit(0.1, 0.14, 1.55, '#17181b', x + 0.1, y1 + 0.48, 1.9); });
    bit(0.3, 0.35, 0.45, '#cfd4d9', -4.1, y1 + 0.17, 1.55, SIL); bit(0.3, 0.28, 1.2, '#efe9db', -4.0, y1 + 0.14, -0.15);      // 전원 버튼 · PCIe 단자
    /* 액티브 쿨러: 알루미늄 판과 핀, 검은 송풍 팬 */
    bit(6.35, 0.3, 4.05, '#c3c8cd', -0.65, y1 + 0.33, 0.05, METAL); for (i = 0; i < 15; i++) bit(0.07, 0.95, 3.5, '#d3d7db', -3.7 + i * 0.22, y1 + 0.9, 0.05, METAL);
    put(group, cylMesh(1.55, 1.55, 0.95, 32, '#1a1b1e', {}), 1.0, y1 + 0.9, 0.05); put(group, cylMesh(0.6, 0.6, 1.0, 24, '#2b2d31', {}), 1.0, y1 + 0.9, 0.05);
    /* 받침 4개 · 높은 핀 헤더 · NPU 보드 */
    holes.forEach(function (p) { put(group, cylMesh(0.27, 0.27, 1.6, 6, '#1b1c1f', {}), p[0], y1 + 0.8, p[1]); put(group, cylMesh(0.25, 0.25, 0.2, 18, '#111214', {}), p[0], y3 + 0.1, p[1]); bit(0.3, 0.03, 0.06, '#3a3d42', p[0], y3 + 0.21, p[1]); });
    bit(5.08, 1.6, 0.5, '#141518', -1.0, y1 + 0.8, -2.45); bit(5.1, 0.85, 0.5, '#141518', -1.0, y3 + 0.42, -2.45);
    for (i = 0; i < 40; i++) bit(0.1, 0.05, 0.1, '#4d5157', -3.413 + (i % 20) * 0.254, y3 + 0.84, i < 20 ? -2.577 : -2.323);
    /* 윤곽: 왼쪽은 PCIe 선이, 아래쪽은 카메라 선이 지나가게 파여 있음 (모양의 y = −z) */
    var G = '#0e7d5a', out = [[-4.25, 2.7], [-4.15, 2.82], [2.15, 2.82], [2.25, 2.72], [2.25, -2.72], [2.15, -2.83], [1.55, -2.83], [1.55, -1.25], [0.51, -1.25], [0.51, -2.83], [-4.15, -2.83], [-4.25, -2.73], [-4.25, -0.75], [-3.82, -0.75], [-3.82, 0.8], [-4.25, 0.8]];
    slab(group, rounded(0, 0, 0, hole, out), 0.16, G, { roughness: 0.4 }, 0, (y2 + y3) / 2, 0, true);
    strip(group, [[-3.5, y3 + 0.12], [-4.2, y3 + 0.14], [-4.62, y3 - 0.1], [-4.78, y3 - 0.7], [-4.72, y1 + 0.75], [-4.45, y1 + 0.4], [-4.0, y1 + 0.3]], 0.03, 0.95, '#17181b', { roughness: 0.5 });
    group.children[group.children.length - 1].position.z = -0.12;
    bit(0.5, 0.2, 1.25, '#efe4cf', -3.45, y3 + 0.1, -0.12); bit(0.22, 0.24, 1.3, '#7a5a34', -3.2, y3 + 0.12, -0.12);
    bit(2.2, 0.16, 2.2, '#b8a795', -1.05, y3 + 0.08, 0.3, { metalness: 0.55, roughness: 0.4 });
    bit(2, 0.2, 2, '#2a5fc0', -1.05, y3 + 0.26, 0.3, { metalness: 0.4, roughness: 0.4 }); for (i = 0; i < 7; i++) bit(0.14, 0.6, 2, '#2f6bd6', -1.98 + i * 0.31, y3 + 0.64, 0.3, { metalness: 0.4, roughness: 0.4 });
    bit(0.45, 0.35, 0.5, '#f1f0ea', 1.85, y3 + 0.17, 1.3); bit(0.2, 0.06, 0.2, '#fff8dc', -1.2, y3 + 0.03, 2.5);
    [[-2.9, -1.5, 0.45, 0.3, 0.2, '#1b1c1f'], [-2.3, -1.6, 0.3, 0.3, 0.14, '#1b1c1f'], [-1.6, -1.7, 0.35, 0.2, 0.12, '#9a7b4f'], [-0.9, -1.6, 0.3, 0.3, 0.1, '#1b1c1f'], [-0.3, -1.75, 0.2, 0.3, 0.12, '#b98a55'], [0.5, -1.6, 0.35, 0.35, 0.1, '#1b1c1f'], [1.0, -1.8, 0.2, 0.3, 0.12, '#b98a55'], [1.5, -1.5, 0.25, 0.25, 0.1, '#1b1c1f'],
      [-3.3, 1.9, 0.35, 0.35, 0.12, '#1b1c1f'], [-2.7, 2.1, 0.3, 0.2, 0.12, '#b98a55'], [-2.2, 1.9, 0.2, 0.3, 0.12, '#b98a55'], [-0.5, 2.0, 0.3, 0.3, 0.1, '#1b1c1f'], [1.9, 2.0, 0.3, 0.3, 0.1, '#1b1c1f'], [-3.1, 1.1, 0.2, 0.3, 0.12, '#b98a55']].forEach(function (p) { bit(p[2], p[4], p[3], p[5], p[0], y3 + p[4] / 2, p[1]); });
    for (i = 0; i < 12; i++) { bit(0.12, 0.07, 0.2, '#c8a06a', -0.2 + (i % 4) * 0.2, y3 + 0.035, 1.75 + Math.floor(i / 4) * 0.3); bit(0.14, 0.06, 0.08, '#dfe3e7', -3.3 + i * 0.42, y3 + 0.03, -1.15 + (i % 3) * 0.12); }
    print(group, 1.5, 0.9, 1.3, y3 + 0.012, 0.1, function (g, W, H) { g.fillStyle = '#fff'; g.fillRect(W * 0.18, H * 0.08, W * 0.64, H * 0.34); word(g, 'NPU HAT+', W / 2, H * 0.25, H * 0.22, G); word(g, 'PCIe Gen3', W / 2, H * 0.66, H * 0.2, '#fff'); });
  };

  /* 조명 스탠드 (3단 · 다리 3개). y 가운데가 0, 위 끝이 볼헤드 자리 */
  MAKERS.light_stand = function (item, group) {
    var h = item.sy, R = item.sx / 2 - 2, y = function (v) { return v - h / 2; }, T = { metalness: 0.55, roughness: 0.38 }, K = '#1d1e21', i;
    [[2.2, 7, h * 0.42], [1.8, h * 0.4, h * 0.72], [1.4, h * 0.7, h - 1.5]].forEach(function (p) { put(group, cylMesh(p[0] / 2, p[0] / 2, p[2] - p[1], 24, '#3b3f45', T), 0, y((p[1] + p[2]) / 2), 0); });
    put(group, cylMesh(0.8, 0.8, 2.4, 20, '#c3c8cd', METAL), 0, y(h - 1.2), 0);
    [[h * 0.41, 1.9], [h * 0.71, 1.6]].forEach(function (p) {       // 높이를 잠그는 고리와 손잡이 나사
      put(group, cylMesh(p[1], p[1], 4.2, 20, K, {}), 0, y(p[0]), 0); put(group, cylMesh(0.45, 0.45, 2.2, 12, '#b9bec4', METAL), p[1] + 0.8, y(p[0]), 0, 0, 0, Math.PI / 2); put(group, boxMesh(1.1, 3, 1, K, {}), p[1] + 2.2, y(p[0]), 0);
    });
    put(group, cylMesh(2.3, 2.3, 4.5, 20, K, {}), 0, y(58), 0); put(group, cylMesh(2.0, 2.0, 3.5, 20, K, {}), 0, y(19), 0); put(group, cylMesh(1.3, 1.1, 1.2, 20, K, {}), 0, y(6.6), 0);
    for (i = 0; i < 3; i++) {
      var a = Math.PI / 2 + i * Math.PI * 2 / 3, c = Math.cos(a), s = Math.sin(a), bar = function (r0, h0, r1, h1, w, t, color) {
        var A = new THREE.Vector3(c * r0, y(h0), s * r0), B = new THREE.Vector3(c * r1, y(h1), s * r1), d = B.clone().sub(A), m = boxMesh(w, d.length(), t, color, T), up = d.clone().normalize(), side = new THREE.Vector3(-s, 0, c);
        m.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(side, up, side.clone().cross(up))); m.position.copy(A).addScaledVector(d, 0.5); group.add(m);
      };
      bar(2.2, 57, R, 1.6, 2.2, 0.9, '#3b3f45'); bar(1.9, 19, R * 0.52, 57 - 55.4 * 0.5 + 0.6, 1.6, 0.5, '#565b62');
      put(group, boxMesh(3, 2.6, 3.4, K, {}), c * 2.9, y(57), s * 2.9, 0, -a); put(group, cylMesh(0.35, 0.35, 3.4, 10, '#b9bec4', METAL), c * R * 0.52, y(29.6), s * R * 0.52, Math.PI / 2, 0, a);
      put(group, new THREE.Mesh(new THREE.SphereGeometry(1.7, 18, 12), makeStandardMat('#121315', RUBBER)), c * R, y(1.7), s * R);
    }
  };
  /* 볼헤드: 아래는 곧게, 위는 카메라와 같이 m.t도 숙임 (앞이 z−). 볼 가운데가 0 */
  MAKERS.ball_head = function (item, group, planes, s) {
    var q = new THREE.Group();
    put(group, cylMesh(1.9, 1.9, 0.9, 32, '#1b1c1f', SATIN_BLACK), 0, -3.35, 0); put(group, cylMesh(1.55, 1.75, 2.6, 32, '#26282c', SATIN_BLACK), 0, -1.7, 0); put(group, cylMesh(1.62, 1.62, 0.18, 32, '#b02a2a', { metalness: 0.5, roughness: 0.35 }), 0, -0.55, 0);
    put(group, new THREE.Mesh(new THREE.SphereGeometry(1.35, 28, 18), makeStandardMat('#c9ced3', METAL)), 0, 0, 0);
    put(group, cylMesh(0.3, 0.3, 1.4, 12, '#b9bec4', METAL), 2.2, -1.6, 0, 0, 0, Math.PI / 2); put(group, new THREE.Mesh(turned(0.85, 1.1, 10, 0.16), makeStandardMat('#1b1c1f', {})), 3.2, -1.6, 0, 0, Math.PI / 2);
    put(q, cylMesh(0.55, 0.7, 1.2, 20, '#c9ced3', METAL), 0, 1.7, 0); put(q, new THREE.Mesh(turned(1.7, 0.45, 36, 0.06), makeStandardMat('#1b1c1f', SATIN_BLACK)), 0, 2.5, 0, Math.PI / 2); put(q, cylMesh(1.55, 1.55, 0.16, 32, '#33363b', RUBBER), 0, 2.79, 0);
    q.rotation.x = -s.m.t * Math.PI / 180; group.add(q);
  };
  /* 납작한 케이블. p = [앞뒤, 위아래, …] 꺾이는 점, 폭은 물체의 z */
  MAKERS.flat_cable = function (item, group, planes, s) {
    var P = [], out = [], i, j;
    for (i = 0; i < s.p.length; i += 2) P.push(new THREE.Vector2(s.p[i], s.p[i + 1]));
    out.push(P[0].toArray());
    for (i = 1; i < P.length - 1; i++) {
      var a = P[i - 1].clone().sub(P[i]), b = P[i + 1].clone().sub(P[i]); a.setLength(a.length() * 0.45).add(P[i]); b.setLength(b.length() * 0.45).add(P[i]);
      for (j = 0; j <= 12; j++) { var k = j / 12; out.push([a.x * (1 - k) * (1 - k) + 2 * P[i].x * k * (1 - k) + b.x * k * k, a.y * (1 - k) * (1 - k) + 2 * P[i].y * k * (1 - k) + b.y * k * k]); }
    }
    out.push(P[P.length - 1].toArray());
    strip(group, out, 0.05, item.sz, s.c || '#eef0f2', { roughness: 0.45 });
  };
  /* 홈이 있는 알루미늄 프로파일 (30 × 30). 길이가 y */
  MAKERS.profile = function (item, group) {
    var a = item.sx / 2, s = new THREE.Shape(), n = a * 0.27, d = a * 0.6, pts = [], i;
    [[1, 0], [0, 1], [-1, 0], [0, -1]].forEach(function (u) { var v = [-u[1], u[0]]; [[a, -a], [a, -n], [d, -n], [d, n], [a, n]].forEach(function (p) { pts.push([u[0] * p[0] + v[0] * p[1], u[1] * p[0] + v[1] * p[1]]); }); });
    pts.forEach(function (p, j) { s[j ? 'lineTo' : 'moveTo'](p[0], p[1]); });
    var g = new THREE.ExtrudeGeometry(s, { depth: item.sy, bevelEnabled: false }); g.translate(0, 0, -item.sy / 2); g.rotateX(Math.PI / 2);
    group.add(new THREE.Mesh(g, makeStandardMat('#cfd4d9', { metalness: 0.55, roughness: 0.38 })));
    for (i = -1; i < 2; i += 2) put(group, boxMesh(item.sx * 0.98, 0.3, item.sz * 0.98, '#26282c', {}), 0, i * (item.sy / 2 - 0.13), 0);
  };
  /* 청정실 문짝: 흰 철판, 투명 창, 막대 손잡이. 폭 x, 높이 y, 두께 z (양면) */
  MAKERS.clean_door = function (item, group) {
    var w = item.sx, h = item.sy, t = item.sz, W = { roughness: 0.4 };
    var s = rounded(w, h, 0.5), k = new THREE.Path(), a = w * 0.24, b0 = h * 0.12, b1 = h * 0.38; k.moveTo(-a, b0); k.lineTo(-a, b1); k.lineTo(a, b1); k.lineTo(a, b0); k.closePath(); s.holes.push(k);
    slab(group, s, t, '#eef1f4', W, 0, 0, 0);
    put(group, boxMesh(a * 2, b1 - b0, 0.6, '#bcd9ea', { transparent: true, opacity: 0.35, roughness: 0.05 }), 0, (b0 + b1) / 2, 0);
    [-1, 1].forEach(function (f) {
      var z = f * (t / 2 + 0.05); [[0, b0, 2 * a + 2, 1], [0, b1, 2 * a + 2, 1]].forEach(function (p) { put(group, boxMesh(p[2], p[3], 0.3, '#3a3e44', {}), p[0], p[1], z); }); [-a, a].forEach(function (x) { put(group, boxMesh(1, b1 - b0, 0.3, '#3a3e44', {}), x, (b0 + b1) / 2, z); });
      put(group, boxMesh(w - 3, h * 0.11, 0.12, '#c3c8cd', METAL), 0, -h / 2 + h * 0.065, z);
      put(group, cylMesh(1.1, 1.1, 32, 18, '#c9ced3', METAL), w / 2 - 8, -2, f * (t / 2 + 4)); [-13, 13].forEach(function (y) { put(group, cylMesh(0.8, 0.8, 4, 14, '#c9ced3', METAL), w / 2 - 8, y - 2, f * (t / 2 + 2), Math.PI / 2); });
    });
  };
  /* 바닥 매트 인쇄: pi/vision/markers.py의 draw_mat()와 같은 색 · 격자 · 기준점 · 마커 흰 여백에, 모형 바닥의 리턴 플랩과 센서 자리를 더했어요.
     m = { k 배율, w · d 모형 cm, flaps [x, z, w, d], spots [x, z, 글], door [z0, z1], marks [x, z], pts [x, z] } (모형 B의 왼쪽 뒤가 0, 0) */
  MAKERS.floor_mat = function (item, group, planes, s) {
    var m = s.m, y = item.sy / 2; put(group, boxMesh(item.sx, item.sy, item.sz, '#dcebf7', { roughness: 0.7 }), 0, 0, 0);
    var cv = document.createElement('canvas'), q = 6.4, g; cv.width = Math.round(item.sx * q); cv.height = Math.round(item.sz * q); g = cv.getContext('2d'); g.textAlign = 'center'; g.textBaseline = 'middle';
    var Q = function (v) { return v * m.k * q; }, line = function (x0, z0, x1, z1, c, w, dash) { g.strokeStyle = c; g.lineWidth = w; g.setLineDash(dash || []); g.beginPath(); g.moveTo(Q(x0), Q(z0)); g.lineTo(Q(x1), Q(z1)); g.stroke(); }, i;
    g.fillStyle = '#dcebf7'; g.fillRect(0, 0, cv.width, cv.height);
    for (i = 1; i < m.w; i++) line(i, 0, i, m.d, i % 5 ? '#c9d6e2' : '#8b97a3', i % 5 ? 1.5 : 3);
    for (i = 1; i < m.d; i++) line(0, i, m.w, i, i % 5 ? '#c9d6e2' : '#8b97a3', i % 5 ? 1.5 : 3);
    m.flaps.forEach(function (f, j) {
      g.fillStyle = 'rgba(24,95,165,0.10)'; g.fillRect(Q(f[0]), Q(f[1]), Q(f[2]), Q(f[3])); g.setLineDash([22, 12]); g.lineWidth = 5; g.strokeStyle = '#185FA5'; g.strokeRect(Q(f[0]), Q(f[1]), Q(f[2]), Q(f[3]));
      word(g, '리턴 플랩 ' + (j + 1), Q(f[0] + f[2] / 2), Q(f[1] + f[3] * 0.56), 34, '#185FA5'); word(g, f[2] * m.k + ' × ' + f[3] * m.k + 'cm', Q(f[0] + f[2] / 2), Q(f[1] + f[3] * 0.76), 38, '#185FA5');
    });
    g.setLineDash([]);
    m.spots.forEach(function (f) { g.lineWidth = 5; g.strokeStyle = '#5f3dc4'; g.beginPath(); g.arc(Q(f[0]), Q(f[1]), 20, 0, 6.3); g.stroke(); word(g, f[2], Q(f[0]), Q(f[1]) + 44, 28, '#5f3dc4'); });
    m.pts.forEach(function (f, j) { line(f[0] - 0.5, f[1], f[0] + 0.5, f[1], '#212529', 4); line(f[0], f[1] - 0.5, f[0], f[1] + 0.5, '#212529', 4); word(g, 'P' + ('0' + (j + 1)).slice(-2), Q(f[0]) + 36, Q(f[1]) + 24, 24, '#212529', 0, ''); });
    word(g, 'B 청정 구역', Q(5.8), Q(11.3), 104, '#185FA5'); word(g, '모형 ' + m.w + ' × ' + m.d + 'cm의 ' + m.k + '배 = ' + m.w * m.k / 100 + ' × ' + (m.d * m.k / 100).toFixed(1) + 'm', Q(5.9), Q(12.75), 36, '#185FA5');
    g.lineWidth = 26; g.strokeStyle = '#333'; g.strokeRect(13, 13, cv.width - 26, cv.height - 26); line(m.w - 0.2, m.door[0], m.w - 0.2, m.door[1], '#e8891c', 40);
    word(g, '문 폭 ' + Math.round((m.door[1] - m.door[0]) * m.k) + 'cm', Q(m.w) - 62, Q((m.door[0] + m.door[1]) / 2), 40, '#e8891c', -Math.PI / 2);
    g.fillStyle = '#fff'; m.marks.forEach(function (f) { var e = m.mark / 2 + 2.5; g.fillRect(f[0] * m.k * q - e * q, f[1] * m.k * q - e * q, 2 * e * q, 2 * e * q); });
    var t = new THREE.CanvasTexture(cv); t.anisotropy = 8;
    put(group, new THREE.Mesh(new THREE.PlaneGeometry(item.sx, item.sz), new THREE.MeshStandardMaterial({ map: t, roughness: 0.65 })), 0, y + 0.02, 0, -Math.PI / 2);
  };
  /* ArUco 마커 한 장: m.b = 안쪽 4 × 4칸 (1 = 흰 칸, 위가 매트 뒤쪽). 둘레 한 칸은 검정 */
  MAKERS.aruco = function (item, group, planes, s) {
    var c = item.sx / 6, y = item.sy / 2, i, j; put(group, boxMesh(item.sx, item.sy, item.sz, '#0b0c0d', { roughness: 0.8 }), 0, 0, 0);
    for (i = 0; i < 4; i++) for (j = 0; j < 4; j++) if (s.m.b[i][j] === '1') put(group, boxMesh(c, 0.05, c, '#ffffff', { roughness: 0.8 }), (j - 1.5) * c, y, (i - 1.5) * c);
  };
  /* 찍히는 범위: 바닥 · 벽 · 앞 입구에서 자른 모양. m = { v 꼭짓점 [x, y, z, …], f 면마다 꼭짓점 번호 } (면은 볼록) */
  MAKERS.view_volume = function (item, group, planes, s) {
    var at = function (i) { return s.m.v.slice(i * 3, i * 3 + 3); }, pos = [], L = [], i;
    s.m.f.forEach(function (f) { for (i = 1; i < f.length - 1; i++) pos.push.apply(pos, at(f[0]).concat(at(f[i]), at(f[i + 1]))); for (i = 0; i < f.length; i++) L.push.apply(L, at(f[i]).concat(at(f[(i + 1) % f.length]))); });
    var g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals();
    group.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: '#ffd43b', transparent: true, opacity: 0.9, side: THREE.DoubleSide, depthWrite: false })));
    var e = new THREE.BufferGeometry(); e.setAttribute('position', new THREE.Float32BufferAttribute(L, 3)); group.add(new THREE.LineSegments(e, new THREE.LineBasicMaterial({ color: '#c98a00' })));
  };
  /* 노광 구역 복장을 한 사람 (후드 · 마스크 · 보안경 · 전신 방진복 · 장갑 · 부츠, docs/노광구역_기준.md 3장). 앞이 z+, 키 175 기준으로 그려 크기에 맞춤 */
  MAKERS.gowned_person = function (item, group) {
    var g = new THREE.Group(), k = item.sy / 175, S = '#e9eff5', F = { roughness: 0.85 }, SEAM = '#aebccb', BOOT = '#dbe4ec'; g.scale.set(k, k, k); g.position.y = -item.sy / 2; group.add(g);
    var patch = function (r, c, o, ph, t0, t1) { var q = new THREE.SphereGeometry(1, 30, 18, Math.PI / 2 - ph, 2 * ph, t0, t1 - t0); q.scale(r[0], r[1], r[2]); q.computeVertexNormals(); put(g, new THREE.Mesh(q, makeStandardMat(c, Object.assign({ side: THREE.DoubleSide }, o))), 0, 163, 0.4); };
    [-1, 1].forEach(function (s) {
      var x = s * 10.2;
      var sole = new THREE.SphereGeometry(1, 26, 16); sole.scale(5.3, 5.6, 14.6); put(g, new THREE.Mesh(sole, makeStandardMat(BOOT, F)), x + s * 0.8, 5.2, 4.2, 0, s * 0.12);
      var pad = new THREE.Shape(); pad.absellipse(0, 0, 5.2, 14.4, 0, Math.PI * 2); slab(g, pad, 1.7, '#8fa0b2', { roughness: 0.9 }, x + s * 0.8, 0.9, 4.2, true).rotation.z = s * 0.12;
      lathe(g, [[6.6, 4], [6.3, 9], [6.7, 18], [7.6, 28], [8.1, 36], [7.5, 38.5]], 1.05, BOOT, F, x, 0, 0);
      [[11.5, 7.05], [33.5, 8.65]].forEach(function (p) { put(g, cylMesh(p[1], p[1], 1.5, 26, SEAM, F), x, p[0], 0); });
      lathe(g, [[7.3, 36], [8.6, 42], [8.5, 52], [9.2, 64], [10, 74], [10.1, 82], [8.8, 90], [5, 96], [0.01, 98]], 1.05, S, F, x * 0.9, 0, 0);
      var sh = [s * 18.2, 138.5, -0.6], el = [s * 25.4, 113, -2.2], wr = [s * 27.6, 91.5, 6.2];
      limb(g, sh, el, 7.4, 5.9, S, F); limb(g, el, wr, 5.9, 4.6, S, F); limb(g, [wr[0], 93.5, 5.4], [wr[0] + s * 0.25, 87.6, 7.7], 4.4, 3.5, '#8fc1e3', { roughness: 0.55 });
      var palm = new THREE.SphereGeometry(1, 20, 14); palm.scale(2.1, 5.3, 4.2); put(g, new THREE.Mesh(palm, makeStandardMat('#8fc1e3', { roughness: 0.55 })), s * 27.9, 82, 9.2, -0.3);
      [-1.5, -0.5, 0.5, 1.5].forEach(function (f) { limb(g, [s * 27.9, 79, 10 + f * 1.9], [s * 27.5, 73.2 + Math.abs(f) * 0.6, 11.6 + f * 1.9], 1.05, 0.85, '#8fc1e3', { roughness: 0.55 }); }); limb(g, [s * 27, 83, 12.6], [s * 25.4, 78.6, 14.6], 1.1, 0.9, '#8fc1e3', { roughness: 0.55 });
    });
    lathe(g, [[0.01, 77], [9, 78], [17, 82], [19.4, 89], [18.7, 97], [17.9, 106], [18.9, 118], [20.2, 130], [19.6, 138], [15.5, 144.5], [9, 149]], 0.64, S, F, 0, 0, 0);
    lathe(g, [[19.4, 134.5], [19.8, 137], [17.4, 142.5], [12.2, 147.5], [9.6, 151], [9.3, 155]], 0.72, '#f3f7fa', F, 0, 0, 0.2);                       // 어깨까지 덮는 후드 자락
    lathe(g, [[9.2, 152], [10.1, 158], [10.3, 163], [9.7, 168.5], [7, 173], [0.01, 175]], 1.12, '#f3f7fa', F, 0, 0, 0.4);
    patch([9.9, 12.2, 11.9], '#e3b596', { roughness: 0.65 }, 0.72, 1.18, 1.95); patch([10.6, 12.6, 12.9], '#cfe2f2', { roughness: 0.8 }, 0.8, 1.66, 2.28);
    [1.8, 1.96, 2.1].forEach(function (t) { patch([10.72, 12.7, 13.02], '#a9c6de', { roughness: 0.8 }, 0.7, t, t + 0.025); });
    patch([11.0, 12.4, 13.3], '#9fd0e8', { transparent: true, opacity: 0.45, roughness: 0.08 }, 0.78, 1.27, 1.62); [[1.24, 1.28], [1.61, 1.65]].forEach(function (t) { patch([11.1, 12.5, 13.4], '#3f5f7d', { roughness: 0.4 }, 0.8, t[0], t[1]); });
    [[-4, 1.47], [4, 1.47]].forEach(function (e) { var b = new THREE.SphereGeometry(0.85, 14, 10); b.scale(1.5, 0.85, 0.5); put(g, new THREE.Mesh(b, makeStandardMat('#3a2c25', { roughness: 0.3 })), e[0] * 0.85, 164.3, 11.3); });
    /* 지퍼 덮개와 허리 밴드 */
    var zip = [[86, 12.5], [97, 12.1], [106, 11.65], [118, 12.4], [130, 13.2], [134, 14.4], [137.5, 14.6], [142.5, 13.2], [147, 9.7]], i;
    for (i = 0; i < zip.length - 1; i++) { var a = zip[i], b = zip[i + 1], m = boxMesh(1.8, Math.hypot(b[0] - a[0], b[1] - a[1]) + 0.3, 0.5, SEAM, F); put(g, m, 0, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, Math.atan2(b[1] - a[1], b[0] - a[0])); }
    var belt = new THREE.CylinderGeometry(18.25, 18.25, 2, 40, 1, true); belt.scale(1, 1, 0.645); put(g, new THREE.Mesh(belt, makeStandardMat(SEAM, Object.assign({ side: THREE.DoubleSide }, F))), 0, 104, 0);
  };
  /* 노란 조명 (예시): 살 위에 얹는 긴 등. 길이가 z, 불빛은 아래쪽 */
  MAKERS.yellow_bar = function (item, group) {
    var w = item.sx, h = item.sy, d = item.sz; put(group, boxMesh(w, h * 0.55, d, '#dfe3e6', SATIN), 0, h * 0.22, 0);
    put(group, new THREE.Mesh(new THREE.BoxGeometry(w * 0.86, h * 0.45, d - 1), makeStandardMat('#ffb300', { emissive: '#ff9500', emissiveIntensity: 0.3, roughness: 0.6 })), 0, -h * 0.27, 0);
  };
  /* USB-C 어댑터 (27W · 52 × 52mm, 두께는 추정)와 연장선 콘센트 */
  MAKERS.usb_c_27w = function (item, group) {
    var w = item.sx, h = item.sy, d = item.sz; slab(group, rounded(w, h, 0.7), d, '#f4f5f6', SATIN, 0, 0, 0);
    var q = new THREE.Group(); print(q, 2.6, 1.2, 0, 0, 0, function (g, W, H) { word(g, '27W', W / 2, H * 0.34, H * 0.42, '#8a929b'); word(g, 'USB-C PD', W / 2, H * 0.76, H * 0.26, '#8a929b'); }); q.rotation.x = Math.PI / 2; q.position.z = d / 2 + 0.01; group.add(q);
  };
  MAKERS.extension_socket = function (item, group) {
    var w = item.sx, h = item.sy, d = item.sz; slab(group, rounded(w, h, 1), d, '#eceff1', SATIN, 0, 0, 0);
    put(group, cylMesh(1.95, 1.95, 0.1, 36, '#cfd4d9', {}), 0, h * 0.12, d / 2 + 0.02, Math.PI / 2); [-0.95, 0.95].forEach(function (x) { put(group, cylMesh(0.24, 0.24, 0.1, 14, '#15171a', {}), x, h * 0.12, d / 2 + 0.06, Math.PI / 2); });
    put(group, cylMesh(0.6, 0.75, 1.2, 16, '#dfe3e6', {}), 0, -h / 2 - 0.5, 0);
  };
  /* 기둥에 무는 판: 아크릴 판 + 집게 + 볼트. 판이 z+, 기둥 가운데가 z = −m.z */
  MAKERS.pole_plate = function (item, group, planes, s) {
    var w = item.sx, h = item.sy, t = 0.4, z = item.sz / 2 - t / 2; slab(group, rounded(w, h, 0.6), t, '#2b2e33', { roughness: 0.35 }, 0, 0, z);
    [-1, 1].forEach(function (k) { var y = k * h * 0.25; put(group, boxMesh(4.2, 1.6, 2.6, '#1b1c1f', SATIN_BLACK), 0, y, z - 1.5); put(group, boxMesh(4.2, 1.6, 0.9, '#1b1c1f', SATIN_BLACK), 0, y, z - 4.0); [-1.7, 1.7].forEach(function (x) { put(group, cylMesh(0.22, 0.22, 4.6, 12, '#c4c9ce', METAL), x, y, z - 2.6, Math.PI / 2); }); });
  };

  /* 부품 하나가 작은 조각 수십 개라서, 그대로 그리면 휴대폰에서 느려요.
     무늬가 없고 불투명한 조각은 색을 점에 넣어 한 덩어리로, 선은 선끼리 한 덩어리로 합쳐요. */
  function merge(list, line) {
    var pos = [], nor = [], col = [], v = new THREE.Vector3(), nm = new THREE.Matrix3();
    list.forEach(function (m) {
      var g = m.geometry, p = g.attributes.position, n = g.attributes.normal, c = m.material.color, idx = g.index;
      nm.getNormalMatrix(m.matrixWorld);
      for (var i = 0, len = idx ? idx.count : p.count; i < len; i++) {
        var k = idx ? idx.getX(i) : i;
        v.fromBufferAttribute(p, k).applyMatrix4(m.matrixWorld); pos.push(v.x, v.y, v.z);
        if (!line) { v.fromBufferAttribute(n, k).applyMatrix3(nm).normalize(); nor.push(v.x, v.y, v.z); }
        col.push(c.r, c.g, c.b);
      }
    });
    var out = new THREE.BufferGeometry();
    out.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    if (!line) out.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
    out.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    return out;
  }
  /* 합칠 때 재질은 세 무리로만 나눠요: 금속 · 매끈함 · 보통 */
  var ENV = null, SKIN = { metal: [0.36, 0.8], gloss: [0.28, 0], matte: [0.72, 0] };
  function bucket(t) { return t.metalness >= 0.5 ? 'metal' : t.roughness <= 0.35 ? 'gloss' : 'matte'; }
  function shiny(t) { if (ENV && t.isMeshStandardMaterial && (t.metalness >= 0.5 || t.roughness <= 0.35)) { t.envMap = ENV; t.envMapIntensity = t.metalness >= 0.5 ? 0.8 : 0.12; } return t; }
  var made = {};                                                          // 종류와 크기가 같은 부품은 모양을 함께 써요
  function pieces(kind, w, h, d, s) {
    var key = [kind, w, h, d].concat(kind === 'cord' ? [s.p.join(','), s.w, s.c, s.t] : s && (s.p || s.m) ? [JSON.stringify([s.p, s.m, s.c])] : []).join(' ');
    if (made[key]) return made[key];
    var group = new THREE.Group(), solid = {}, lines = [], list = [];
    MAKERS[kind]({ kind: kind, sx: w, sy: h, sz: d }, group, [], s);
    group.updateMatrixWorld(true);
    group.traverse(function (m) {
      if (m.isLineSegments) lines.push(m);
      else if (m.isMesh) {
        var t = m.material;
        if (!Array.isArray(t) && !t.userData.keep && !t.map && t.isMeshStandardMaterial && !t.emissive.getHex() && !(t.transparent && t.opacity < 0.8)) (solid[bucket(t)] = solid[bucket(t)] || []).push(m);
        else list.push({ geometry: m.geometry, material: t, matrix: m.matrixWorld.clone() });
      }
    });
    var same = new THREE.Matrix4();
    Object.keys(solid).forEach(function (k) { list.unshift({ geometry: merge(solid[k]), material: new THREE.MeshStandardMaterial({ vertexColors: true, roughness: SKIN[k][0], metalness: SKIN[k][1], side: THREE.DoubleSide }), matrix: same }); });
    list.forEach(function (p) { [].concat(p.material).forEach(shiny); });
    if (lines.length) list.push({ geometry: merge(lines, true), material: new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.45 }), matrix: same, line: true });
    return made[key] = list;
  }
  /* s = 물체의 shape 전체: c가 있으면 재료의 색을 바꾸고, cord는 p(점) · w(굵기) · t(투명도)도 써요 */
  function build(kind, w, h, d, s) {
    var group = new THREE.Group();
    s = s || {};
    pieces(kind, w, h, d, s).forEach(function (p) {
      var mat = Array.isArray(p.material) ? p.material.map(function (t) { return t.clone(); }) : p.material.clone();
      var m = p.line ? new THREE.LineSegments(p.geometry, mat) : new THREE.Mesh(p.geometry, mat);
      if (s.c && kind !== 'cord' && p.material.userData && p.material.userData.keep) mat.color.set(s.c);
      m.matrixAutoUpdate = false; m.matrix.copy(p.matrix);
      group.add(m);
    });
    return group;
  }
  return { has: function (kind) { return Object.prototype.hasOwnProperty.call(MAKERS, kind); }, build: build, setEnv: function (t) { ENV = t; } };
})();
if (typeof module !== 'undefined') module.exports = PartShapes;
