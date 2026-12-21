/* Pinguin-Modell aus dem Taktik-Labor (taktik-labor/quelltext/inhalt/roboter/pinguin/modell.glb):
   Meter, z nach oben, vorne = +x. Die Räder baut das Labor selbst aus radkoerper/rollengummi/rollenstahl
   zusammen; hier genauso. Maße aus koerper.json ("rad"), Radwinkel aus roboter.json. */
window.prepPinguin = function (scene) {
  var RAD = { r: 0.025, arm: 0.08, n: 18, rMitte: 0.021, winkel: [60, 180, 300] };
  var src = {}, weg = [];
  scene.traverse(function (o) {
    if (!o.isMesh) return;
    if (/^(rad|rollen)/.test(o.name)) { src[o.name] = o; weg.push(o); }
    else if (o.name === 'mulde47') weg.push(o);   // Mulde für den kleinen Ball; wir zeigen den großen (74 mm)
  });
  weg.forEach(function (o) { o.parent.remove(o); });
  if (src.radkoerper && src.rollengummi && src.rollenstahl) RAD.winkel.forEach(function (g) {
    var a = -g * Math.PI / 180, rad = new THREE.Group(), tag = ('00' + g).slice(-3);
    rad.position.set(RAD.arm * Math.cos(a), RAD.arm * Math.sin(a), RAD.r); rad.rotation.z = a;
    var nabe = src.radkoerper.clone(); nabe.rotation.z = Math.PI; nabe.name = 'rad_nabe_' + tag; rad.add(nabe);   // im CAD zeigt die Nabe nach −x
    for (var j = 0; j < RAD.n; j++) {
      var t = j * 2 * Math.PI / RAD.n;
      [src.rollengummi, src.rollenstahl].forEach(function (s) {
        var r = s.clone(); r.name = 'rad_rollen_' + tag;
        r.position.set(0, RAD.rMitte * Math.sin(t), RAD.rMitte * Math.cos(t)); r.rotation.x = -t; rad.add(r);
      });
    }
    scene.add(rad);
  });
  var hoch = new THREE.Group(); hoch.rotation.x = -Math.PI / 2; hoch.add(scene);   // z nach oben → y nach oben
  return hoch;
};
