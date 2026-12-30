(function () {
  var canvas = document.getElementById("particles");
  if (!canvas) return;
  var ctx = canvas.getContext("2d");

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var width, height, dpr;
  var particles = [];
  var mouse = { x: null, y: null };

  var LINK_DIST = 130;
  var MOUSE_DIST = 160;

  function isDark() {
    var attr = document.documentElement.getAttribute("data-theme");
    if (attr) return attr === "dark";
    return window.matchMedia("(prefers-color-scheme: dark)").matches;
  }

  function colors() {
    return isDark()
      ? { dot: "231,233,236", line: "231,233,236", accent: "224,164,90" }
      : { dot: "35,38,43", line: "35,38,43", accent: "201,130,42" };
  }

  function resize() {
    dpr = window.devicePixelRatio || 1;
    width = window.innerWidth;
    height = window.innerHeight;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    canvas.style.width = width + "px";
    canvas.style.height = height + "px";
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    seed();
  }

  function seed() {
    var count = Math.min(90, Math.max(35, Math.floor((width * height) / 14000)));
    particles = [];
    for (var i = 0; i < count; i++) {
      particles.push({
        x: Math.random() * width,
        y: Math.random() * height,
        vx: (Math.random() - 0.5) * 0.35,
        vy: (Math.random() - 0.5) * 0.35,
        r: 1.4 + Math.random() * 1.2,
        excited: 0
      });
    }
  }

  function step() {
    for (var i = 0; i < particles.length; i++) {
      var p = particles[i];
      p.x += p.vx;
      p.y += p.vy;
      if (p.x < 0 || p.x > width) p.vx *= -1;
      if (p.y < 0 || p.y > height) p.vy *= -1;
      if (p.excited > 0.01) p.excited *= 0.94; else p.excited = 0;
    }
  }

  function draw() {
    var c = colors();
    ctx.clearRect(0, 0, width, height);

    for (var i = 0; i < particles.length; i++) {
      var p = particles[i];

      for (var j = i + 1; j < particles.length; j++) {
        var q = particles[j];
        var dx = p.x - q.x, dy = p.y - q.y;
        var dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < LINK_DIST) {
          var alpha = (1 - dist / LINK_DIST) * 0.35;
          ctx.strokeStyle = "rgba(" + c.line + "," + alpha.toFixed(3) + ")";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(q.x, q.y);
          ctx.stroke();
        }
      }

      if (mouse.x !== null) {
        var mdx = p.x - mouse.x, mdy = p.y - mouse.y;
        var mdist = Math.sqrt(mdx * mdx + mdy * mdy);
        if (mdist < MOUSE_DIST) {
          var malpha = (1 - mdist / MOUSE_DIST) * 0.55;
          ctx.strokeStyle = "rgba(" + c.accent + "," + malpha.toFixed(3) + ")";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(mouse.x, mouse.y);
          ctx.stroke();
        }
      }
    }

    for (var k = 0; k < particles.length; k++) {
      var pt = particles[k];
      var boost = pt.excited || 0;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, pt.r + boost * 2, 0, Math.PI * 2);
      ctx.fillStyle = boost > 0.02
        ? "rgba(" + c.accent + "," + Math.min(0.9, 0.5 + boost).toFixed(3) + ")"
        : "rgba(" + c.dot + ",0.55)";
      ctx.fill();
    }
  }

  function loop() {
    step();
    draw();
    requestAnimationFrame(loop);
  }

  window.addEventListener("resize", resize);
  window.addEventListener("mousemove", function (e) {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
  });
  window.addEventListener("mouseleave", function () {
    mouse.x = null;
    mouse.y = null;
  });

  window.addEventListener("click", function (e) {
    var cx = e.clientX, cy = e.clientY;
    for (var i = 0; i < particles.length; i++) {
      var p = particles[i];
      var dx = p.x - cx, dy = p.y - cy;
      var dist = Math.sqrt(dx * dx + dy * dy);
      if (dist < 150) {
        var force = (1 - dist / 150) * 2.5;
        var nx = dist === 0 ? 0 : dx / dist;
        var ny = dist === 0 ? 0 : dy / dist;
        p.vx += nx * force;
        p.vy += ny * force;
        p.excited = 1;
      }
    }
  });

  resize();
  if (reduceMotion) {
    draw();
  } else {
    loop();
  }
})();
