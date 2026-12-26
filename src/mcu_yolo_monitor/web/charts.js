(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function isNum(v) {
    return typeof v === "number" && Number.isFinite(v);
  }

  function fmtPct(v) {
    return isNum(v) ? (v * 100).toFixed(1) + "%" : "-";
  }

  function fmtNum(v, dec) {
    return isNum(v) ? v.toFixed(dec) : "-";
  }

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#1d4ed8";
  }

  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs).forEach(function (k) {
      node.setAttribute(k, String(attrs[k]));
    });
    return node;
  }

  function renderLegend(container, series) {
    container.textContent = "";
    series.forEach(function (s) {
      const item = document.createElement("span");
      item.className = "legend-item";
      const sw = document.createElement("span");
      sw.className = s.dashed ? "legend-swatch is-dashed" : "legend-swatch";
      if (s.dashed) {
        sw.style.borderTopColor = cssVar(s.varName);
      } else {
        sw.style.background = cssVar(s.varName);
      }
      const lbl = document.createElement("span");
      lbl.textContent = s.label;
      item.appendChild(sw);
      item.appendChild(lbl);
      container.appendChild(item);
    });
  }

  function findRowByEpoch(ordered, epoch) {
    for (let i = 0; i < ordered.length; i++) {
      if (ordered[i].epoch === epoch) return ordered[i];
    }
    return null;
  }

  function drawLineChart(svg, tooltipEl, rows, series, opts) {
    const options = opts || {};
    const prevEpoch = svg.getAttribute("data-tip-epoch");
    const wasTipOpen = !tooltipEl.classList.contains("hidden") && prevEpoch !== null && prevEpoch !== "";
    svg.textContent = "";

    const W = 640;
    const H = 320;
    const padL = 56;
    const padR = 18;
    const padT = 20;
    const padB = 38;
    const pw = W - padL - padR;
    const ph = H - padT - padB;
    const gridCol = cssVar("--grid-line");
    const axisCol = cssVar("--axis-line");
    const textCol = cssVar("--muted");

    const baseRows = Array.isArray(options.baselineEpochs) && options.baselineEpochs.length
      ? options.baselineEpochs.slice().sort(function (a, b) { return a.epoch - b.epoch; })
      : [];
    const baseSeries = Array.isArray(options.baselineSeries) ? options.baselineSeries : [];

    if (!rows.length && !baseRows.length) {
      tooltipEl.classList.add("hidden");
      tooltipEl.textContent = "";
      const msg = svgEl("text", {
        x: W / 2,
        y: H / 2,
        "text-anchor": "middle",
        fill: textCol,
        "font-size": 14,
      });
      msg.textContent = options.waitingText || "Waiting for first epoch data...";
      svg.appendChild(msg);
      svg.onpointermove = null;
      svg.onclick = null;
      svg.onpointerleave = null;
      svg.onkeydown = null;
      return;
    }

    const ordered = rows.slice().sort(function (a, b) {
      return a.epoch - b.epoch;
    });

    let yMax = options.fixedMax || 0.1;
    if (!options.fixedMax) {
      ordered.forEach(function (r) {
        series.forEach(function (s) {
          const val = r[s.key];
          if (isNum(val) && val > yMax) yMax = val;
        });
      });
      baseRows.forEach(function (r) {
        baseSeries.forEach(function (s) {
          const val = r[s.key];
          if (isNum(val) && val > yMax) yMax = val;
        });
      });
      yMax = Math.max(yMax * 1.12, 0.05);
    }

    const allEpochs = ordered.length ? ordered : baseRows;
    let minEp = allEpochs[0].epoch;
    let maxEp = allEpochs[allEpochs.length - 1].epoch;
    if (baseRows.length) {
      minEp = Math.min(minEp, baseRows[0].epoch);
      maxEp = Math.max(maxEp, baseRows[baseRows.length - 1].epoch);
    }
    maxEp = Math.max(minEp + 1, maxEp);
    const epSpan = Math.max(1, maxEp - minEp);

    for (let i = 0; i <= 4; i++) {
      const frac = i / 4;
      const yy = padT + ph - frac * ph;
      svg.appendChild(svgEl("line", {
        x1: padL,
        y1: yy.toFixed(1),
        x2: W - padR,
        y2: yy.toFixed(1),
        stroke: i === 0 ? axisCol : gridCol,
        "stroke-width": i === 0 ? 1.5 : 1,
      }));
      const lbl = svgEl("text", {
        x: padL - 8,
        y: (yy + 4).toFixed(1),
        "text-anchor": "end",
        fill: textCol,
        "font-size": 12,
      });
      lbl.textContent = options.pct ? Math.round(frac * yMax * 100) + "%" : (frac * yMax).toFixed(3);
      svg.appendChild(lbl);
    }

    const lastRealEp = ordered.length ? ordered[ordered.length - 1].epoch : maxEp;
    const xTickMax = Math.max(lastRealEp, baseRows.length ? baseRows[baseRows.length - 1].epoch : lastRealEp);
    const midEp = Math.floor((minEp + xTickMax) / 2);
    const ticks = Array.from(new Set([minEp, midEp, xTickMax]));
    ticks.forEach(function (ep) {
      const xx = padL + ((ep - minEp) / epSpan) * pw;
      const tLbl = svgEl("text", {
        x: xx.toFixed(1),
        y: H - 10,
        "text-anchor": "middle",
        fill: textCol,
        "font-size": 12,
      });
      tLbl.textContent = "Ep " + ep;
      svg.appendChild(tLbl);
    });

    if (isNum(options.bestEpoch) && options.bestEpoch >= minEp && options.bestEpoch <= maxEp) {
      const bx = padL + ((options.bestEpoch - minEp) / epSpan) * pw;
      svg.appendChild(svgEl("line", {
        x1: bx.toFixed(1),
        y1: padT,
        x2: bx.toFixed(1),
        y2: padT + ph,
        stroke: cssVar("--c-teal"),
        "stroke-width": 1.5,
        "stroke-dasharray": "5 4",
      }));
    }

    // Draw baseline dashed series underneath active curves
    if (baseRows.length && baseSeries.length) {
      baseSeries.forEach(function (s) {
        const col = cssVar(s.varName);
        const pts = [];
        baseRows.forEach(function (r) {
          const val = r[s.key];
          if (!isNum(val)) return;
          const xx = padL + ((r.epoch - minEp) / epSpan) * pw;
          const frac = Math.max(0, Math.min(1, val / yMax));
          const yy = padT + ph - frac * ph;
          pts.push(xx.toFixed(1) + "," + yy.toFixed(1));
        });
        if (pts.length > 1) {
          svg.appendChild(svgEl("polyline", {
            fill: "none",
            stroke: col,
            "stroke-width": 2,
            "stroke-dasharray": "6 4",
            opacity: "0.78",
            points: pts.join(" "),
          }));
        }
      });
    }

    // Draw active series
    series.forEach(function (s) {
      const col = cssVar(s.varName);
      const pts = [];
      let lastPt = null;
      ordered.forEach(function (r) {
        const val = r[s.key];
        if (!isNum(val)) return;
        const xx = padL + ((r.epoch - minEp) / epSpan) * pw;
        const frac = Math.max(0, Math.min(1, val / yMax));
        const yy = padT + ph - frac * ph;
        pts.push(xx.toFixed(1) + "," + yy.toFixed(1));
        lastPt = { x: xx, y: yy };
      });
      if (pts.length > 1) {
        svg.appendChild(svgEl("polyline", {
          fill: "none",
          stroke: col,
          "stroke-width": 2.4,
          points: pts.join(" "),
        }));
      }
      if (lastPt) {
        svg.appendChild(svgEl("circle", {
          cx: lastPt.x.toFixed(1),
          cy: lastPt.y.toFixed(1),
          r: 4,
          fill: col,
        }));
      }
    });

    const guide = svgEl("line", {
      class: "hover-guide",
      x1: 0,
      y1: padT,
      x2: 0,
      y2: padT + ph,
      stroke: axisCol,
      "stroke-width": 1.2,
      "stroke-dasharray": "3 3",
      visibility: "hidden",
    });
    svg.appendChild(guide);

    const navRows = ordered.length ? ordered : baseRows;
    let activeIdx = navRows.length - 1;

    function hideTooltip() {
      svg.removeAttribute("data-tip-epoch");
      guide.setAttribute("visibility", "hidden");
      tooltipEl.classList.add("hidden");
      tooltipEl.textContent = "";
    }

    function showRowAtIndex(idx) {
      activeIdx = Math.max(0, Math.min(navRows.length - 1, idx));
      const nearest = navRows[activeIdx];
      svg.setAttribute("data-tip-epoch", String(nearest.epoch));
      const gx = padL + ((nearest.epoch - minEp) / epSpan) * pw;
      guide.setAttribute("x1", gx.toFixed(1));
      guide.setAttribute("x2", gx.toFixed(1));
      guide.setAttribute("visibility", "visible");

      const parts = [];
      if (ordered.length) {
        const curRow = findRowByEpoch(ordered, nearest.epoch);
        if (curRow) {
          series.forEach(function (s) {
            const v = curRow[s.key];
            parts.push(s.short + ": " + (options.pct ? fmtPct(v) : fmtNum(v, 4)));
          });
        }
      }
      if (baseRows.length && baseSeries.length) {
        const bRow = findRowByEpoch(baseRows, nearest.epoch);
        if (bRow) {
          baseSeries.forEach(function (s) {
            const v = bRow[s.key];
            parts.push(s.short + ": " + (options.pct ? fmtPct(v) : fmtNum(v, 4)));
          });
        }
      }
      tooltipEl.textContent = "Ep " + nearest.epoch + (parts.length ? " | " + parts.join(" | ") : "");
      tooltipEl.classList.remove("hidden");
    }

    if (wasTipOpen) {
      const targetEpNum = Number(prevEpoch);
      const matchIdx = navRows.findIndex(function (r) {
        return r.epoch === targetEpNum;
      });
      if (matchIdx >= 0) showRowAtIndex(matchIdx);
      else hideTooltip();
    }

    function pickClientX(clientX) {
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      const svgX = ((clientX - rect.left) / rect.width) * W;
      const ratio = Math.max(0, Math.min(1, (svgX - padL) / pw));
      const targetEp = minEp + ratio * epSpan;
      let bestIdx = 0;
      let bestDist = Infinity;
      navRows.forEach(function (r, idx) {
        const d = Math.abs(r.epoch - targetEp);
        if (d < bestDist) {
          bestDist = d;
          bestIdx = idx;
        }
      });
      showRowAtIndex(bestIdx);
    }

    svg.onpointermove = function (ev) {
      pickClientX(ev.clientX);
    };
    svg.onclick = function (ev) {
      pickClientX(ev.clientX);
    };
    svg.onpointerleave = function (ev) {
      if (ev.pointerType === "mouse") hideTooltip();
    };
    svg.onkeydown = function (ev) {
      if (ev.key === "ArrowLeft") {
        ev.preventDefault();
        showRowAtIndex(activeIdx - 1);
      } else if (ev.key === "ArrowRight") {
        ev.preventDefault();
        showRowAtIndex(activeIdx + 1);
      } else if (ev.key === "Escape") {
        hideTooltip();
      }
    };
  }

  function renderTelemetryCanvas(canvas, wrapEl, tooltipEl, hist, cfg, tipIdx, waitingText) {
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(240, Math.floor(rect.width || wrapEl.clientWidth || 640));
    const height = 220;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
    }

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const surfaceCol = cssVar("--surface");
    const gridCol = cssVar("--grid-line");
    const axisCol = cssVar("--axis-line");
    const mutedCol = cssVar("--muted");

    ctx.fillStyle = surfaceCol;
    ctx.fillRect(0, 0, width, height);

    const padL = 42;
    const padR = 16;
    const padT = 16;
    const padB = 28;
    const pw = width - padL - padR;
    const ph = height - padT - padB;

    ctx.font = "12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    ctx.textBaseline = "middle";

    if (!hist.length) {
      ctx.fillStyle = mutedCol;
      ctx.textAlign = "center";
      ctx.fillText(waitingText || "Collecting first telemetry samples...", width / 2, height / 2);
      tooltipEl.classList.add("hidden");
      return;
    }

    for (let i = 0; i <= 4; i++) {
      const frac = i / 4;
      const yy = padT + ph - frac * ph;
      ctx.strokeStyle = i === 0 ? axisCol : gridCol;
      ctx.lineWidth = i === 0 ? 1.5 : 1;
      ctx.beginPath();
      ctx.moveTo(padL, yy);
      ctx.lineTo(width - padR, yy);
      ctx.stroke();

      ctx.fillStyle = mutedCol;
      ctx.textAlign = "right";
      ctx.fillText(String(Math.round(frac * cfg.yMax)), padL - 6, yy);
    }

    const n = hist.length;
    const denom = Math.max(1, n - 1);
    const ticks = Array.from(new Set([0, Math.floor((n - 1) / 2), n - 1]));
    ctx.fillStyle = mutedCol;
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    ticks.forEach(function (idx) {
      const xx = n === 1 ? padL : padL + (idx / denom) * pw;
      const label = hist[idx].ts ? String(hist[idx].ts).slice(-8) : "#" + idx;
      ctx.fillText(label, xx, height - padB + 8);
    });

    cfg.series.forEach(function (s) {
      const col = cssVar(s.varName);
      ctx.strokeStyle = col;
      ctx.fillStyle = col;
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      let started = false;
      let lastPt = null;
      hist.forEach(function (item, idx) {
        const val = item[s.key];
        if (!isNum(val)) return;
        const xx = n === 1 ? padL : padL + (idx / denom) * pw;
        const clamped = Math.max(0, Math.min(1, val / cfg.yMax));
        const yy = padT + ph - clamped * ph;
        if (!started) {
          ctx.moveTo(xx, yy);
          started = true;
        } else {
          ctx.lineTo(xx, yy);
        }
        lastPt = { x: xx, y: yy };
      });
      if (started) ctx.stroke();
      if (lastPt) {
        ctx.beginPath();
        ctx.arc(lastPt.x, lastPt.y, 4, 0, Math.PI * 2);
        ctx.fill();
      }
    });

    if (isNum(tipIdx) && tipIdx >= 0 && tipIdx < n) {
      const idx = tipIdx;
      const item = hist[idx];
      const gx = n === 1 ? padL : padL + (idx / denom) * pw;
      ctx.strokeStyle = axisCol;
      ctx.lineWidth = 1.2;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(gx, padT);
      ctx.lineTo(gx, padT + ph);
      ctx.stroke();
      ctx.setLineDash([]);

      const parts = cfg.series.map(function (s) {
        const v = item[s.key];
        return s.short + ": " + (isNum(v) ? v.toFixed(1) : "-");
      });
      tooltipEl.textContent = (item.ts || "-") + " | " + parts.join(" | ");
      tooltipEl.classList.remove("hidden");
    } else {
      tooltipEl.classList.add("hidden");
    }
  }

  function clearChartHover(svg, tooltipEl) {
    svg.removeAttribute("data-tip-epoch");
    const guide = svg.querySelector(".hover-guide");
    if (guide) guide.setAttribute("visibility", "hidden");
    tooltipEl.classList.add("hidden");
  }

  window.MTM_CHARTS = {
    renderLegend: renderLegend,
    drawLineChart: drawLineChart,
    renderTelemetryCanvas: renderTelemetryCanvas,
    clearChartHover: clearChartHover,
  };
})();
