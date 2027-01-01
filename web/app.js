/* FPL Stocks frontend. No build step and no libraries: reads window.FPL_DATA from data/data.js. */
(() => {
  "use strict";

  const D = window.FPL_DATA;
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (v, d = 1) => (v == null || Number.isNaN(Number(v)) ? "–" : Number(v).toFixed(d));
  const pct = (v) => (v == null ? "–" : `${Math.round(v * 100)}%`);
  const signed = (v, d = 1) => `${v > 0.049 ? "+" : v < -0.049 ? "−" : "±"}${Math.abs(v).toFixed(d)}`;
  const trend = (v) => (v > 0.049 ? "up" : v < -0.049 ? "down" : "flat");

  if (!D) {
    $("#no-data").hidden = false;
    $("main").hidden = true;
    return;
  }

  const CATEGORIES = ["Premium", "Safe", "Volatile", "Avoid"];
  const TAG_FILTERS = ["Differential", "Value", "Undervalued", "Rising", "Falling", "Double gameweek", "Overperforming"];
  const CAT_COLOR = { Premium: "#bf5af2", Safe: "#64d2ff", Volatile: "#ff9f0a", Avoid: "#636366" };
  const HINTS = {
    Premium: "High floor and high ceiling: reliable and explosive. Your captain shortlist.",
    Safe: "High floor, lower ceiling: rarely blanks, rarely hauls.",
    Volatile: "Low floor, high ceiling: blanks often, hauls sometimes. Picks for chasing rank.",
    Avoid: "Low floor and low ceiling, or unlikely to play this gameweek.",
    Differential: `Strong xP (top quarter of his position) but owned by under ${10}% of managers.`,
    Value: "Top 15% for projected points per £1m.",
    Undervalued: "Season goals and assists are well below what his xG and xA deserved: a bounce-back candidate.",
    Overperforming: "Scoring well above his xG and xA: returns may cool off.",
    Rising: "Projected points per match up by 1+ since last gameweek.",
    Falling: "Projected points per match down by 1+ since last gameweek.",
    "Double gameweek": "Two fixtures this gameweek.",
  };
  const COMP = {
    appearance: ["Appearance", "#8e8e93"], goals: ["Goals", "#30d158"], assists: ["Assists", "#64d2ff"],
    clean_sheet: ["Clean sheet", "#0a84ff"], defcon: ["DefCon", "#bf5af2"], bonus: ["Bonus", "#ffd60a"],
    saves: ["Saves", "#5e5ce6"], conceded: ["Conceded", "#ff453a"], cards: ["Cards", "#ff9f0a"],
  };

  const meta = D.meta;
  const floorPct = Math.round((meta.floor_tail || 0.2) * 100);
  const ceilPct = Math.round((meta.ceiling_tail || 0.1) * 100);

  /** Plain-language explanations behind every ⓘ button. */
  const INFO = {
    xp: ["Expected points (xP)", "The average FPL points he'd score if this gameweek were played thousands of times. It's the app's \"share price\". In a double gameweek it covers both matches."],
    change: ["Change", "How much his projected points per match moved since last gameweek's projection. Green means rising, red means falling."],
    chart: ["Reading the chart", "The line is what the model projected before each deadline, using only information available at the time. Bars are what he actually scored. The shaded band is his likely range: 8 in 10 simulated gameweeks land inside it."],
    floor: ["Floor", `His average score across the worst ${floorPct}% of simulated gameweeks. A high floor means he rarely lets you down.`],
    ceiling: ["Ceiling", `His average score across the best ${ceilPct}% of simulated gameweeks. A high ceiling means a big haul is possible.`],
    p_haul: ["Chance of 10+", "The share of simulated gameweeks where he scores 10 points or more."],
    p_blank: ["Chance of 2 or fewer", "The share of simulated gameweeks where he scores 2 points or fewer, which FPL managers call a blank."],
    p_play: ["Chance to play", "How likely he is to get on the pitch at all, based on his recent minutes and FPL's injury and suspension flags."],
    p_start: ["Chance to start", "How likely he is to be in the starting XI. It leans heavily on his last few matches, because rotation changes quickly."],
    volatility: ["Volatility", "How much his actual points have jumped around this season (the standard deviation, in games he played). Higher means more boom or bust."],
    xp_per_m: ["xP per £m", "Projected points divided by his price. Good for finding cheap players who score above their price."],
    season_points: ["Season points", "His total FPL points so far this season."],
    goals_xg: ["Goals vs xG", "Expected goals (xG) adds up how likely each of his shots was to go in. If he has far fewer goals than his xG, he may have been unlucky, and that often turns around."],
    assists_xa: ["Assists vs xA", "Expected assists (xA) adds up how likely each of his passes was to become a goal."],
    defcon: ["DefCon hits", "Matches where he reached FPL's defensive contribution target, worth 2 points. Defenders need 10 clearances, blocks, interceptions and tackles. Midfielders and forwards need 12, with ball recoveries also counting."],
    price: ["Price", "His current FPL price."],
    own: ["Ownership", "The percentage of FPL managers who own him. Under 10% makes him a differential: if he hauls, you gain on most rivals."],
    category: ["Pick categories", "Players likely to play are compared with others in their position. Premium: high floor and high ceiling. Safe: high floor, lower ceiling. Volatile: low floor, high ceiling. Avoid: low on both, or unlikely to play."],
    breakdown: ["Where the points come from", "His expected points split by source: playing time, goals, assists, clean sheets, DefCon, bonus and saves, minus deductions for goals conceded and cards."],
    fixtures: ["Next gameweeks", "Upcoming opponents, coloured by FPL's difficulty rating (green is easier, red is harder), with his projected points for each gameweek. H is home, A is away."],
    team_total: ["Projected points", "The sum of your starting XI's projected points, with your captain counted twice. Bench players aren't included."],
    risk_mix: ["Risk mix", "How much of your XI's projected points come from each kind of pick. A mostly-Volatile team suits chasing rank; a mostly-Safe team suits protecting a lead."],
    whatif: ["What-if transfers", "Try transfers here to see how they change your projection. Nothing changes your real FPL team: make the move on the FPL site when you're happy."],
    rmse: ["RMSE", "Root mean squared error: the typical size of a miss, in points, with big misses counting extra. Lower is better."],
    corr: ["Correlation", "How closely predictions and actual points move together: 1 is perfect, 0 is no relationship. Rank correlation only asks whether players were put in the right order."],
    top10: ["Top 10% picks", "If you had picked the model's top tenth of players every gameweek, this is how many points each would have averaged."],
    tested: ["Backtest size", "How many player-gameweek predictions were checked. Each one was made using only data from before that gameweek's deadline, so it's a fair test."],
    team_ratings: ["Team ratings", "Attack and defence strength from opponent-adjusted expected goals, weighted toward recent matches. 1.00 is league average."],
  };
  const players = D.players;
  const byId = new Map(players.map((p) => [p.id, p]));
  const store = {
    get(k, d) { try { const v = localStorage.getItem(`fplstocks:${k}`); return v ? JSON.parse(v) : d; } catch { return d; } },
    set(k, v) { try { localStorage.setItem(`fplstocks:${k}`, JSON.stringify(v)); } catch { /* storage unavailable */ } },
  };
  const stars = new Set(store.get("stars", []));
  const maxPrice = Math.ceil(Math.max(...players.map((p) => p.price)) * 2) / 2;
  const state = {
    view: "market", pos: "ALL", sort: "xp", query: "", showAll: false, selected: null, range: 10,
    cat: "Premium", scrPos: "ALL", scrMax: maxPrice, scrSort: { key: "xp", dir: -1 }, team: null, activeSlot: null,
  };

  // ------------------------------------------------------------------ info buttons

  const info = (key) => `<button type="button" class="info" data-info="${key}" aria-label="What does this mean?" aria-expanded="false">i</button>`;
  const pop = $("#infopop");
  let popFor = null;

  function openInfo(btn) {
    const key = btn.dataset.info;
    const [title, body] = key.startsWith("tag:") ? [key.slice(4), HINTS[key.slice(4)] || ""] : INFO[key] || [key, ""];
    pop.innerHTML = `<b>${esc(title)}</b><p>${esc(body)}</p>`;
    pop.hidden = false;
    const r = btn.getBoundingClientRect();
    const w = pop.offsetWidth, h = pop.offsetHeight;
    const left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, window.innerWidth - w - 8));
    const top = r.bottom + 8 + h > window.innerHeight ? r.top - h - 8 : r.bottom + 8;
    pop.style.left = `${left}px`;
    pop.style.top = `${Math.max(8, top)}px`;
    if (popFor) popFor.setAttribute("aria-expanded", "false");
    btn.setAttribute("aria-expanded", "true");
    popFor = btn;
  }

  function closeInfo() {
    pop.hidden = true;
    if (popFor) popFor.setAttribute("aria-expanded", "false");
    popFor = null;
  }

  document.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-info]");
    if (btn) {
      e.stopPropagation();
      if (popFor === btn) closeInfo(); else openInfo(btn);
      return;
    }
    if (!e.target.closest("#infopop")) closeInfo();
  }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeInfo(); });
  window.addEventListener("scroll", closeInfo, { passive: true });

  // ------------------------------------------------------------------ header

  function renderHeader() {
    const dl = meta.deadline ? new Date(meta.deadline) : null;
    let when = "";
    if (dl) {
      const ms = dl - Date.now();
      const local = dl.toLocaleString(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" });
      if (ms > 0) {
        const h = Math.floor(ms / 36e5), d = Math.floor(h / 24);
        when = `deadline ${local} · in ${d ? `${d}d ${h % 24}h` : `${h}h ${Math.floor(ms / 6e4) % 60}m`}`;
      } else {
        when = `deadline ${local} · passed, new projections coming soon`;
      }
    }
    $("#gwinfo").innerHTML = `<strong>GW${meta.next_gw}</strong> ${esc(when)}`;

    const updated = new Date(meta.generated_at);
    $("#updated").textContent = `Projections updated ${updated.toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}.`;

    const notes = [];
    if (meta.demo) notes.push("Demo mode: a simulated season with fictional players and teams. Run <code>python build.py</code> for real FPL data.");
    const ageDays = (Date.now() - updated) / 864e5;
    if (!meta.demo && ageDays > 2) notes.push(`These projections were last updated ${Math.floor(ageDays)} days ago and may be out of date.`);
    if (notes.length) { $("#banner").innerHTML = notes.join(" "); $("#banner").hidden = false; }

    // The My Team tab needs a squad baked in at build time; hide it on sites built without one
    if (!D.my_team) $(".tab[data-view='team']").hidden = true;
  }

  function showView(view) {
    state.view = view;
    $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.view === view));
    $$(".view").forEach((v) => { v.hidden = v.id !== `view-${view}`; });
    if (view === "market") renderDetail();
    if (view === "screener") renderScreener();
    if (view === "team") renderTeam();
    if (view === "model") renderModel();
  }

  // ------------------------------------------------------------------ small charts

  function sparkline(values, w = 72, h = 30) {
    if (!values || values.length < 2) return `<svg width="${w}" height="${h}"></svg>`;
    const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
    const pts = values.map((v, i) => `${(i / (values.length - 1)) * w},${h - 3 - ((v - lo) / span) * (h - 6)}`);
    const color = values[values.length - 1] >= values[0] ? "var(--up)" : "var(--down)";
    return `<svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline points="${pts.join(" ")}" fill="none" stroke="${color}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
  }

  function niceStep(max) {
    const raw = max / 4;
    return [1, 2, 5, 10, 20].find((s) => s >= raw) || 20;
  }

  const tooltip = $("#tooltip");
  function showTip(evt, html) {
    tooltip.innerHTML = html;
    tooltip.hidden = false;
    const x = Math.min(evt.clientX + 14, window.innerWidth - tooltip.offsetWidth - 8);
    tooltip.style.left = `${x}px`;
    tooltip.style.top = `${evt.clientY - tooltip.offsetHeight - 10}px`;
  }
  const hideTip = () => { tooltip.hidden = true; };
  const tipRow = (k, v) => `<div class="tt-row"><span>${k}</span><span>${v}</span></div>`;

  /** Main stock-style chart: xP line, likely-range band, actual-points bars, next gameweek dashed. */
  function priceChart(el, rows, range) {
    const data = range ? rows.slice(-(range + 1)) : rows;
    const n = data.length;
    if (!n) { el.innerHTML = '<div class="list-empty">No history yet for this player.</div>'; return; }
    const W = el.clientWidth || 640, H = el.clientHeight || 270;
    const pad = { l: 6, r: 40, t: 18, b: 24 };
    const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    const maxY = Math.max(4, ...data.map((r) => Math.max(r[3] ?? 0, r[4] ?? 0, r[1] ?? 0))) * 1.08;
    const step = n > 1 ? iw / (n - 1) : iw;
    const x = (i) => pad.l + (n === 1 ? iw / 2 : i * step);
    const y = (v) => pad.t + ih - (v / maxY) * ih;
    const past = data.filter((r) => r[4] != null);
    const first = data[0][1], last = data[n - 1][1];
    const color = last >= first ? "#30d158" : "#ff453a";
    const s = niceStep(maxY);

    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Projected and actual points by gameweek">`;
    for (let v = 0; v <= maxY; v += s) {
      svg += `<line x1="${pad.l}" x2="${W - pad.r}" y1="${y(v)}" y2="${y(v)}" stroke="#2c2c2e"/>`;
      svg += `<text x="${W - pad.r + 8}" y="${y(v) + 4}" fill="#8e8e93" font-size="11">${v}</text>`;
    }
    const band = data.map((r, i) => `${x(i)},${y(r[3] ?? r[1])}`).concat(
      data.map((r, i) => `${x(i)},${y(r[2] ?? r[1])}`).reverse());
    svg += `<polygon points="${band.join(" ")}" fill="${color}" opacity="0.10"/>`;
    const barW = Math.max(3, Math.min(20, step * 0.42));
    data.forEach((r, i) => {
      if (r[4] == null) return;
      const top = y(Math.max(r[4], 0));
      svg += `<rect x="${x(i) - barW / 2}" y="${top}" width="${barW}" height="${Math.max(1, pad.t + ih - top)}" rx="2" fill="${r[4] >= 10 ? "#8e8e93" : "#48484a"}"/>`;
    });
    if (past.length > 1) {
      svg += `<polyline points="${data.slice(0, past.length).map((r, i) => `${x(i)},${y(r[1])}`).join(" ")}" fill="none" stroke="${color}" stroke-width="2.2" stroke-linejoin="round"/>`;
    }
    const nextIdx = n - 1;
    if (data[nextIdx][4] == null) {
      if (past.length) {
        const a = past.length - 1;
        svg += `<line x1="${x(a)}" y1="${y(data[a][1])}" x2="${x(nextIdx)}" y2="${y(data[nextIdx][1])}" stroke="${color}" stroke-width="2" stroke-dasharray="4 4"/>`;
      }
      svg += `<circle cx="${x(nextIdx)}" cy="${y(data[nextIdx][1])}" r="5" fill="#1c1c1e" stroke="${color}" stroke-width="2.2"/>`;
      svg += `<text x="${x(nextIdx)}" y="${y(data[nextIdx][1]) - 10}" text-anchor="end" fill="${color}" font-size="12" font-weight="600">GW${data[nextIdx][0]} ${num(data[nextIdx][1])}</text>`;
    }
    const every = Math.ceil(n / 9);
    data.forEach((r, i) => {
      if (i % every === 0 || i === n - 1) svg += `<text x="${x(i)}" y="${H - 6}" text-anchor="middle" fill="#8e8e93" font-size="11">${r[0]}</text>`;
    });
    svg += `<line class="hover-line" x1="0" x2="0" y1="${pad.t}" y2="${pad.t + ih}" stroke="#f5f5f7" stroke-opacity="0.5" stroke-width="1" visibility="hidden" pointer-events="none"/>`;
    svg += `<rect class="hover-zone" x="${pad.l}" y="0" width="${iw}" height="${H}" fill="transparent"/></svg>`;
    el.innerHTML = svg;

    const zone = $(".hover-zone", el), line = $(".hover-line", el), svgEl = $("svg", el);
    zone.addEventListener("mousemove", (evt) => {
      const rect = svgEl.getBoundingClientRect();
      const mx = ((evt.clientX - rect.left) / rect.width) * W;
      const i = Math.max(0, Math.min(n - 1, Math.round((mx - pad.l) / (step || 1))));
      const r = data[i];
      line.setAttribute("x1", x(i)); line.setAttribute("x2", x(i)); line.setAttribute("visibility", "visible");
      showTip(evt, `<b>Gameweek ${r[0]}</b>${tipRow("Projected", num(r[1]))}${tipRow("Likely range", `${num(r[2], 0)}–${num(r[3], 0)}`)}${
        r[4] == null ? tipRow("Actual", "not played yet") : tipRow("Actual", `${num(r[4], 0)} pts`) + tipRow("Minutes", num(r[5], 0))}`);
    });
    zone.addEventListener("mouseleave", () => { line.setAttribute("visibility", "hidden"); hideTip(); });
  }

  /** Simple multi-line chart used on the Model tab. series: [{name, color, values: [[x, y], ...]}] */
  function lineChart(el, series, yLabel) {
    const W = el.clientWidth || 600, H = 240, pad = { l: 36, r: 12, t: 12, b: 26 };
    const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    const xs = series[0].values.map((v) => v[0]);
    const ys = series.flatMap((s) => s.values.map((v) => v[1]));
    const lo = Math.min(...ys) * 0.9, hi = Math.max(...ys) * 1.05;
    const x = (v) => pad.l + ((v - xs[0]) / Math.max(1, xs[xs.length - 1] - xs[0])) * iw;
    const y = (v) => pad.t + ih - ((v - lo) / (hi - lo || 1)) * ih;
    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(yLabel)} by gameweek">`;
    for (let k = 0; k <= 4; k++) {
      const v = lo + ((hi - lo) * k) / 4;
      svg += `<line x1="${pad.l}" x2="${W - pad.r}" y1="${y(v)}" y2="${y(v)}" stroke="#2c2c2e"/><text x="${pad.l - 6}" y="${y(v) + 4}" text-anchor="end" fill="#8e8e93" font-size="11">${v.toFixed(1)}</text>`;
    }
    xs.forEach((v) => { svg += `<text x="${x(v)}" y="${H - 6}" text-anchor="middle" fill="#8e8e93" font-size="11">${v}</text>`; });
    series.forEach((s) => {
      svg += `<polyline points="${s.values.map((v) => `${x(v[0])},${y(v[1])}`).join(" ")}" fill="none" stroke="${s.color}" stroke-width="2"/>`;
    });
    el.innerHTML = `${svg}</svg>`;
  }

  // ------------------------------------------------------------------ market

  function filteredPlayers() {
    const q = state.query.trim().toLowerCase();
    let list = players.filter((p) => {
      if (state.pos === "STAR") { if (!stars.has(p.id)) return false; } else if (state.pos !== "ALL" && p.pos !== state.pos) return false;
      if (!state.showAll && state.pos !== "STAR" && p.p_play < 0.3 && !q) return false;
      if (q && !(`${p.name} ${p.full_name} ${p.team}`.toLowerCase().includes(q))) return false;
      return true;
    });
    const key = state.sort;
    list = list.sort((a, b) => (b[key] ?? -1e9) - (a[key] ?? -1e9));
    return list;
  }

  function renderList() {
    const list = filteredPlayers();
    const shown = list.slice(0, 250);
    $("#list").innerHTML = shown.length ? shown.map((p) => `
      <li class="row${p.id === state.selected ? " selected" : ""}" data-id="${p.id}">
        <div><div class="ticker">${esc(p.name)}</div>
          <div class="sub"><span class="dot" style="background:${CAT_COLOR[p.category]}"></span>${esc(p.team)} · ${p.pos} · £${num(p.price)}m${stars.has(p.id) ? " · ★" : ""}</div></div>
        ${sparkline(p.spark)}
        <div class="row-right"><div class="price">${num(p.xp)}</div><div class="pill ${trend(p.xp_change)}">${signed(p.xp_change)}</div></div>
      </li>`).join("") : '<li class="list-empty">No players match.</li>';
    if (!state.selected && shown.length) select(shown[0].id);
  }

  function select(id) {
    state.selected = id;
    $$(".row").forEach((r) => r.classList.toggle("selected", Number(r.dataset.id) === id));
    renderDetail();
  }

  function renderDetail() {
    const p = byId.get(state.selected);
    const el = $("#detail");
    if (!p) { el.innerHTML = '<div class="list-empty">Pick a player from the list.</div>'; return; }
    const s = p.season || {};
    const chg = p.xp_change || 0;
    const fixtureText = p.n_fix === 0 ? "No fixture this gameweek" : p.n_fix > 1 ? "Double gameweek" : "";
    const comps = Object.entries(p.components);
    const positive = comps.filter(([, v]) => v > 0);
    const posTotal = positive.reduce((a, [, v]) => a + v, 0) || 1;

    el.innerHTML = `
      <div class="d-head">
        <div><h1 class="d-name">${esc(p.name)}</h1>
          <div class="d-meta">${esc(p.full_name)} · ${esc(p.team)} · ${p.pos} · £${num(p.price)}m · ${num(p.own)}% owned</div></div>
        <button class="star${stars.has(p.id) ? " on" : ""}" id="star-btn" aria-pressed="${stars.has(p.id)}">★ ${stars.has(p.id) ? "Starred" : "Star"}</button>
      </div>
      <div class="d-price"><span class="big">${num(p.xp)}</span><span class="unit">xP ${info("xp")}</span>
        <span class="chg ${trend(chg)}">${signed(chg)} per match since last GW</span>${info("change")}</div>
      <div class="d-caption">Projected points for GW${meta.next_gw}${fixtureText ? ` · ${fixtureText}` : ""}</div>
      <div class="ranges">${[[5, "5 GW"], [10, "10 GW"], [0, "Season"]].map(([r, l]) =>
        `<button class="range${state.range === r ? " active" : ""}" data-range="${r}">${l}</button>`).join("")}${info("chart")}</div>
      <div class="chart" id="chart"></div>
      <div class="legend"><span><i style="background:linear-gradient(90deg,#30d158 50%,#ff453a 50%)"></i>Projected before each deadline (green = rising over this range)</span>
        <span><i style="background:#48484a;height:8px"></i>Actual points</span>
        <span><i style="background:#8e8e93;opacity:.35;height:8px"></i>Likely range</span></div>
      <div class="badges"><span class="badge cat cat-${p.category}">${p.category}</span>${info("category")}${p.tags.map((t) =>
        HINTS[t] ? `<button type="button" class="badge badge-btn" data-info="tag:${esc(t)}">${esc(t)} <span class="badge-i">i</span></button>` : `<span class="badge">${esc(t)}</span>`).join("")}</div>
      <div class="grid">
        ${cell("Floor", num(p.floor), "floor")}
        ${cell("Ceiling", num(p.ceiling), "ceiling")}
        ${cell("Chance of 10+", pct(p.p_haul), "p_haul")}
        ${cell("Chance of ≤2", pct(p.p_blank), "p_blank")}
        ${cell("Chance to play", pct(p.p_play), "p_play")}
        ${cell("Chance to start", pct(p.p_start), "p_start")}
        ${cell("Volatility", num(s.volatility), "volatility")}
        ${cell("xP per £m", num(p.xp_per_m, 2), "xp_per_m")}
        ${cell("Season points", num(s.points, 0), "season_points")}
        ${cell("Goals / xG", `${num(s.goals, 0)} / ${num(s.xg)}`, "goals_xg")}
        ${cell("Assists / xA", `${num(s.assists, 0)} / ${num(s.xa)}`, "assists_xa")}
        ${cell("DefCon hits", num(s.defcon_hits, 0), "defcon")}
      </div>
      <div class="section-title">Where the points come from ${info("breakdown")}</div>
      <div class="stack">${positive.map(([k, v]) => `<span style="width:${(v / posTotal) * 100}%;background:${COMP[k][1]}" title="${COMP[k][0]} ${num(v, 2)}"></span>`).join("")}</div>
      <div class="comp-list">${comps.map(([k, v]) => `<div><span><span class="dot" style="background:${COMP[k][1]}"></span>${COMP[k][0]}</span><b>${v >= 0 ? "" : "−"}${num(Math.abs(v), 2)}</b></div>`).join("")}</div>
      <div class="section-title">Next gameweeks ${info("fixtures")}</div>
      <div class="outlook">${p.outlook.map((o) => `
        <div class="gwcard"><div class="gw">GW${o.gw}</div>
          <div class="fx">${o.fixtures.length ? o.fixtures.map((f) => `<span class="fxtag diff-${f.diff}">${esc(f.opp)} (${f.home ? "H" : "A"})</span>`).join("") : '<span class="fxtag diff-3">No fixture</span>'}</div>
          <div class="xp">${num(o.xp)} <span class="d-caption">xP</span></div></div>`).join("")}</div>
      ${p.news ? `<div class="news">${esc(p.news)}</div>` : ""}`;

    priceChart($("#chart"), D.history[p.id] || [], state.range);
    $("#star-btn").onclick = () => {
      if (stars.has(p.id)) stars.delete(p.id); else stars.add(p.id);
      store.set("stars", [...stars]);
      renderList(); renderDetail();
    };
    $$(".range", el).forEach((b) => { b.onclick = () => { state.range = Number(b.dataset.range); renderDetail(); }; });
  }

  function cell(label, value, infoKey) {
    return `<div class="cell"><div class="k">${label}${infoKey ? info(infoKey) : ""}</div><div class="v">${value}</div></div>`;
  }

  // ------------------------------------------------------------------ screener

  function renderScreener() {
    $("#cat-chips").innerHTML = [...CATEGORIES, ...TAG_FILTERS].map((c) =>
      `<button class="chip${state.cat === c ? " active" : ""}" data-cat="${esc(c)}">${CATEGORIES.includes(c) ? `<span class="dot" style="background:${CAT_COLOR[c]}"></span>` : ""}${esc(c)}</button>`).join("");
    $("#cat-hint").innerHTML = `${esc(HINTS[state.cat] || "")} ${CATEGORIES.includes(state.cat) ? info("category") : ""}`;
    $("#scr-price").max = maxPrice;
    $("#scr-price").value = state.scrMax;
    $("#scr-price-out").textContent = `£${num(state.scrMax)}m`;

    const rows = players.filter((p) => (CATEGORIES.includes(state.cat) ? p.category === state.cat : p.tags.includes(state.cat))
      && (state.scrPos === "ALL" || p.pos === state.scrPos) && p.price <= state.scrMax);
    const { key, dir } = state.scrSort;
    rows.sort((a, b) => {
      const va = a[key], vb = b[key];
      return typeof va === "string" ? dir * va.localeCompare(vb) : dir * ((va ?? -1e9) - (vb ?? -1e9));
    });
    const cols = [["name", "Player", "l"], ["team", "Team", "l"], ["pos", "Pos", "l"], ["price", "Price"], ["xp", "xP"],
      ["floor", "Floor"], ["ceiling", "Ceiling"], ["p_haul", "10+ chance"], ["own", "Owned"], ["xp_per_m", "xP/£m"], ["xp_change", "Change"]];
    const fmtCell = (p, k) => ({
      price: `£${num(p.price)}m`, p_haul: pct(p.p_haul), own: `${num(p.own)}%`, xp_per_m: num(p.xp_per_m, 2),
      xp_change: `<span class="chg ${trend(p.xp_change)}">${signed(p.xp_change)}</span>`, name: `<b>${esc(p.name)}</b>`,
    }[k] ?? (typeof p[k] === "number" ? num(p[k]) : esc(p[k])));
    const colInfo = { price: "price", xp: "xp", floor: "floor", ceiling: "ceiling", p_haul: "p_haul", own: "own", xp_per_m: "xp_per_m", xp_change: "change" };
    $("#scr-table").innerHTML = `<thead><tr>${cols.map(([k, l, a]) =>
      `<th class="${a || ""}${key === k ? " sorted" : ""}" data-key="${k}">${l}${key === k ? (dir < 0 ? " ↓" : " ↑") : ""}${colInfo[k] ? info(colInfo[k]) : ""}</th>`).join("")}</tr></thead>
      <tbody>${rows.slice(0, 200).map((p) => `<tr data-id="${p.id}">${cols.map(([k, , a]) => `<td class="${a || ""}">${fmtCell(p, k)}</td>`).join("")}</tr>`).join("")
      || `<tr><td colspan="${cols.length}" class="l">No players in this group at this price.</td></tr>`}</tbody>`;
  }

  // ------------------------------------------------------------------ my team

  function initTeam() {
    const t = D.my_team;
    if (!t || !t.picks || !t.picks.length) return null;
    const picks = [...t.picks].sort((a, b) => a.slot - b.slot);
    const squad = picks.map((p) => p.element);
    const cap = picks.find((p) => p.is_captain);
    return { name: t.name, gw: t.gw || t.gameweek, bank: t.bank || 0, squad, original: [...squad],
      captain: cap ? cap.element : null, transfers: [] };
  }

  const xpOf = (id) => byId.get(id)?.xp ?? 0;

  function teamTotals(team) {
    const xi = team.squad.slice(0, 11);
    if (!xi.includes(team.captain)) team.captain = xi.reduce((a, b) => (xpOf(b) > xpOf(a) ? b : a), xi[0]);
    const total = xi.reduce((a, id) => a + xpOf(id), 0) + xpOf(team.captain);
    const best = xi.reduce((a, b) => (xpOf(b) > xpOf(a) ? b : a), xi[0]);
    const mix = {};
    xi.forEach((id) => { const p = byId.get(id); if (p) mix[p.category] = (mix[p.category] || 0) + p.xp; });
    const clubs = {};
    team.squad.forEach((id) => { const p = byId.get(id); if (p) clubs[p.team] = (clubs[p.team] || 0) + 1; });
    return { total, best, mix, clubs };
  }

  /** Best legal XI by xP: 1 GK, at least 3 DEF, 2 MID, 1 FWD. */
  function optimise(team) {
    const sq = team.squad.map((id) => byId.get(id)).filter(Boolean);
    const by = (pos) => sq.filter((p) => p.pos === pos).sort((a, b) => b.xp - a.xp);
    const gk = by("GKP"), def = by("DEF"), mid = by("MID"), fwd = by("FWD");
    const xi = [gk[0], ...def.slice(0, 3), ...mid.slice(0, 2), fwd[0]].filter(Boolean);
    const rest = [...def.slice(3), ...mid.slice(2), ...fwd.slice(1)].sort((a, b) => b.xp - a.xp);
    while (xi.length < 11 && rest.length) xi.push(rest.shift());
    const order = ["GKP", "DEF", "MID", "FWD"];
    xi.sort((a, b) => order.indexOf(a.pos) - order.indexOf(b.pos));
    const bench = [gk[1], ...rest].filter(Boolean);
    team.squad = [...xi, ...bench].map((p) => p.id);
    team.captain = xi.reduce((a, b) => (b.xp > a.xp ? b : a)).id;
  }

  function pcard(id, slot, team) {
    const p = byId.get(id);
    if (!p) return `<div class="pcard"><div class="nm">Unknown</div></div>`;
    return `<div class="pcard${state.activeSlot === slot ? " active" : ""}" data-slot="${slot}" title="${esc(p.category)} · click to find a replacement">
      ${team.captain === id ? '<div class="cap">C</div>' : ""}
      <div class="nm">${esc(p.name)}</div><div class="tm">${esc(p.team)} · £${num(p.price)}m</div>
      <div class="xp">${num(p.xp)}</div><div class="bar" style="background:${CAT_COLOR[p.category]}"></div></div>`;
  }

  function renderTeam() {
    const el = $("#view-team");
    if (!state.team) state.team = initTeam();
    const team = state.team;
    if (!team) {
      el.innerHTML = `<div class="card" style="max-width:640px"><h3>Connect your FPL team</h3>
        <p class="prose">Find your team ID in the web address of your Points page on the FPL site:
        <code>fantasy.premierleague.com/entry/<b>1234567</b>/event/18</code>. Then run:</p>
        <p><code>python build.py --team-id 1234567</code></p>
        <p class="prose">No password needed. FPL Stocks reads your squad as of the last deadline. Transfers you
        make for the upcoming gameweek appear after that deadline passes.</p></div>`;
      return;
    }
    const { total, best, mix, clubs } = teamTotals(team);
    const xi = team.squad.slice(0, 11), bench = team.squad.slice(11);
    const rowsByPos = ["GKP", "DEF", "MID", "FWD"].map((pos) =>
      xi.map((id, i) => [id, i]).filter(([id]) => byId.get(id)?.pos === pos));
    const mixTotal = Object.values(mix).reduce((a, b) => a + b, 0) || 1;
    const over = Object.entries(clubs).filter(([, n]) => n > 3).map(([c]) => c);
    const hits = Math.max(0, team.transfers.length - 1) * 4;

    let cands = "";
    if (state.activeSlot != null) {
      const out = byId.get(team.squad[state.activeSlot]);
      const budget = out.price + team.bank;
      const list = players.filter((p) => p.pos === out.pos && !team.squad.includes(p.id) && p.price <= budget + 1e-9
        && ((clubs[p.team] || 0) - (p.team === out.team ? 1 : 0)) < 3 && p.n_fix > 0)
        .sort((a, b) => b.xp - a.xp).slice(0, 30);
      cands = `<div class="card"><h3>Replace ${esc(out.name)}</h3>
        <div class="d-caption">Budget £${num(budget)}m · same position · max 3 per club</div>
        <ul class="cands">${list.map((p) => {
          const d = p.xp - out.xp;
          return `<li data-in="${p.id}"><span><b>${esc(p.name)}</b> <span class="d-caption">${esc(p.team)} · £${num(p.price)}m · ${p.category}</span></span>
            <span>${num(p.xp)} <span class="${d >= 0 ? "gain" : "loss"}">${signed(d)}</span></span></li>`;
        }).join("") || '<li class="list-empty">No affordable replacements.</li>'}</ul>
        <button class="btn" id="cancel-swap" style="margin-top:8px">Cancel</button></div>`;
    }

    el.innerHTML = `<div class="team-layout">
      <div><div class="pitch">${rowsByPos.map((r) => `<div class="pitch-row">${r.map(([id, i]) => pcard(id, i, team)).join("")}</div>`).join("")}</div>
        <div class="bench"><div class="section-title" style="margin-top:0">Bench</div>
          <div class="pitch-row">${bench.map((id, i) => pcard(id, i + 11, team)).join("")}</div></div></div>
      <div class="side">
        <div class="card"><h3>${esc(team.name)} · GW${meta.next_gw}</h3>
          <div class="kpi">${num(total)} <small>projected points (captain doubled)</small>${info("team_total")}</div>
          <div class="d-caption">Bank £${num(team.bank)}m · squad as of the GW${esc(team.gw)} deadline</div>
          ${over.length ? `<p class="warn">More than 3 players from ${over.map(esc).join(", ")}.</p>` : ""}
          <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap">
            <button class="btn" id="opt-btn">Best lineup</button>
            ${best !== team.captain ? `<button class="btn" id="cap-btn">Captain ${esc(byId.get(best)?.name)} (${num(xpOf(best))})</button>` : ""}
          </div></div>
        <div class="card"><h3>Risk mix of your XI ${info("risk_mix")}</h3>
          <div class="mix">${CATEGORIES.filter((c) => mix[c]).map((c) => `<span style="width:${(mix[c] / mixTotal) * 100}%;background:${CAT_COLOR[c]}"></span>`).join("")}</div>
          <div class="mix-legend">${CATEGORIES.filter((c) => mix[c]).map((c) => `<span><span class="dot" style="background:${CAT_COLOR[c]}"></span>${c} ${Math.round((mix[c] / mixTotal) * 100)}%</span>`).join("")}</div>
          <p class="d-caption">Share of your XI's projected points coming from each kind of pick.</p></div>
        ${cands}
        <div class="card"><h3>What-if transfers ${info("whatif")}</h3>
          ${team.transfers.length ? `<ul class="cands">${team.transfers.map((t) => `<li><span>${esc(byId.get(t.out)?.name)} → <b>${esc(byId.get(t.in)?.name)}</b></span><span class="${t.gain >= 0 ? "gain" : "loss"}">${signed(t.gain)}</span></li>`).join("")}</ul>
            <p class="d-caption">${team.transfers.length} move${team.transfers.length > 1 ? "s" : ""}. Each move beyond your free transfers costs 4 points${hits ? ` (${hits} if you only have 1 free)` : ""}.</p>
            <button class="btn" id="reset-btn">Reset to my real squad</button>`
            : '<p class="d-caption">Click any player to see replacements you can afford. Nothing here changes your real FPL team: make the transfer in FPL when you are happy.</p>'}
          <p class="d-caption">Prices are current prices; your FPL selling price can be a little lower.</p></div>
      </div></div>`;

    $$(".pcard[data-slot]", el).forEach((c) => {
      c.onclick = () => { const s = Number(c.dataset.slot); state.activeSlot = state.activeSlot === s ? null : s; renderTeam(); };
    });
    $$("[data-in]", el).forEach((li) => {
      li.onclick = () => {
        const slot = state.activeSlot, outId = team.squad[slot], inId = Number(li.dataset.in);
        const out = byId.get(outId), inn = byId.get(inId);
        team.bank = Math.round((team.bank + out.price - inn.price) * 10) / 10;
        team.squad[slot] = inId;
        team.transfers.push({ out: outId, in: inId, gain: slot < 11 ? inn.xp - out.xp : 0 });
        state.activeSlot = null;
        renderTeam();
      };
    });
    const on = (id, fn) => { const b = $(id, el); if (b) b.onclick = fn; };
    on("#cancel-swap", () => { state.activeSlot = null; renderTeam(); });
    on("#opt-btn", () => { optimise(team); renderTeam(); });
    on("#cap-btn", () => { team.captain = best; renderTeam(); });
    on("#reset-btn", () => { state.team = initTeam(); state.activeSlot = null; renderTeam(); });
  }

  // ------------------------------------------------------------------ model

  function renderModel() {
    const el = $("#view-model");
    const b = D.backtest;
    if (!b || !b.available) {
      el.innerHTML = '<div class="card"><h3>Backtest</h3><p class="prose">Not enough finished gameweeks to test the model yet.</p></div>';
      return;
    }
    const m = b.overall.model, t = b.overall.trailing_4gw;
    const better = ((t.rmse - m.rmse) / t.rmse) * 100;
    const fpl = b.overall.fpl_ep_next, same = b.overall.model_same_gws;
    const pos = Object.keys(b.by_position.model);
    el.innerHTML = `
      <div class="kpis">
        <div class="card"><h3>Prediction error (RMSE) ${info("rmse")}</h3><div class="kpi">${num(m.rmse, 2)} <small>vs ${num(t.rmse, 2)} for a 4-GW average</small></div>
          <div class="chg ${better > 0 ? "up" : "down"}">${better > 0 ? `${num(better)}% lower error` : `${num(-better)}% higher error`}</div></div>
        <div class="card"><h3>Correlation with actual ${info("corr")}</h3><div class="kpi">${num(m.corr, 2)} <small>vs ${num(t.corr, 2)}</small></div>
          <div class="d-caption">Rank correlation ${num(m.rank_corr, 2)} vs ${num(t.rank_corr, 2)}</div></div>
        <div class="card"><h3>Top 10% picks averaged ${info("top10")}</h3><div class="kpi">${num(b.top_decile.model, 2)} <small>pts vs ${num(b.top_decile.trailing_4gw, 2)}</small></div>
          <div class="d-caption">Everyone averaged ${num(b.top_decile.everyone, 2)}</div></div>
        <div class="card"><h3>Tested on ${info("tested")}</h3><div class="kpi">${m.n.toLocaleString()} <small>predictions</small></div>
          <div class="d-caption">GW${b.gws[0]}–${b.gws[b.gws.length - 1]}, each made only from earlier gameweeks</div></div>
      </div>
      ${fpl ? `<div class="card" style="margin-top:12px"><h3>Against FPL's own prediction (from your snapshots)</h3>
        <div class="kpi">${num(same.rmse, 2)} <small>model RMSE vs ${num(fpl.rmse, 2)} for FPL's ep_next, on ${fpl.n.toLocaleString()} predictions</small></div></div>` : ""}
      <div class="model-grid">
        <div class="card"><h3>Error by gameweek</h3><div id="rmse-chart"></div>
          <div class="legend"><span><i style="background:#30d158"></i>Model</span><span><i style="background:#8e8e93"></i>4-GW average</span></div></div>
        <div class="card"><h3>By position</h3><table class="table"><thead><tr><th class="l">Pos</th><th>Model RMSE</th><th>4-GW RMSE</th><th>Model corr</th><th>4-GW corr</th></tr></thead>
          <tbody>${pos.map((p) => { const a = b.by_position.model[p], c = b.by_position.trailing_4gw[p];
            return `<tr><td class="l">${p}</td><td>${num(a.rmse, 2)}</td><td>${num(c.rmse, 2)}</td><td>${num(a.corr, 2)}</td><td>${num(c.corr, 2)}</td></tr>`; }).join("")}</tbody></table></div>
      </div>
      <div class="model-grid">
        <div class="card"><h3>How to read this</h3><div class="prose">
          <p>Every past prediction was made as if it were that gameweek's deadline: the model only saw earlier matches. This is a <b>walk-forward backtest</b>, so it measures real forecasting skill, not hindsight.</p>
          <p><b>RMSE</b> is the typical size of a miss in points. Single gameweeks are very random, so even a good model misses by about 2 points per player. The <b>4-gameweek average</b> is the simple baseline to beat.</p>
          <p><b>Top 10% picks</b> shows what you would have scored per player by picking the model's top tenth each week.</p>
          <p>Known limits: no injury flags for past gameweeks, no cross-season history yet, team-mates simulated independently.</p></div></div>
        <div class="card"><h3>Team ratings ${info("team_ratings")}</h3><table class="table"><thead><tr><th class="l">Team</th><th>Attack</th><th>Defence (leakiness)</th></tr></thead>
          <tbody>${[...D.teams].sort((a, c) => c.attack - a.attack).map((tm) => `<tr><td class="l">${esc(tm.name)}</td><td>${num(tm.attack, 2)}</td><td>${num(tm.defence, 2)}</td></tr>`).join("")}</tbody></table>
          <p class="d-caption">1.00 = league average. Attack above 1 scores more; defence above 1 concedes more.</p></div>
      </div>`;
    lineChart($("#rmse-chart"), [
      { name: "Model", color: "#30d158", values: b.by_gw.map((r) => [r.gw, r.model]) },
      { name: "4-GW average", color: "#8e8e93", values: b.by_gw.map((r) => [r.gw, r.trailing_4gw]) },
    ], "RMSE");
  }

  // ------------------------------------------------------------------ events

  $$(".tab").forEach((t) => { t.onclick = () => showView(t.dataset.view); });
  $("#search").addEventListener("input", (e) => { state.query = e.target.value; renderList(); });
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; renderList(); });
  $("#show-all").addEventListener("change", (e) => { state.showAll = e.target.checked; renderList(); });
  $("#pos-chips").addEventListener("click", (e) => {
    const b = e.target.closest(".chip"); if (!b) return;
    state.pos = b.dataset.pos;
    $$("#pos-chips .chip").forEach((c) => c.classList.toggle("active", c === b));
    renderList();
  });
  $("#list").addEventListener("click", (e) => { const r = e.target.closest(".row"); if (r) select(Number(r.dataset.id)); });
  document.addEventListener("keydown", (e) => {
    if (state.view !== "market" || !["ArrowDown", "ArrowUp"].includes(e.key) || e.target.tagName === "INPUT") return;
    const ids = $$(".row").map((r) => Number(r.dataset.id));
    const i = ids.indexOf(state.selected) + (e.key === "ArrowDown" ? 1 : -1);
    if (ids[i] != null) { e.preventDefault(); select(ids[i]); $(`.row[data-id="${ids[i]}"]`).scrollIntoView({ block: "nearest" }); }
  });
  $("#cat-chips").addEventListener("click", (e) => { const b = e.target.closest(".chip"); if (b) { state.cat = b.dataset.cat; renderScreener(); } });
  $("#scr-pos").addEventListener("change", (e) => { state.scrPos = e.target.value; renderScreener(); });
  $("#scr-price").addEventListener("input", (e) => { state.scrMax = Number(e.target.value); renderScreener(); });
  $("#scr-table").addEventListener("click", (e) => {
    const th = e.target.closest("th");
    if (th) {
      const k = th.dataset.key;
      state.scrSort = { key: k, dir: state.scrSort.key === k ? -state.scrSort.dir : -1 };
      renderScreener();
      return;
    }
    const tr = e.target.closest("tr[data-id]");
    if (tr) {
      state.query = ""; $("#search").value = ""; state.showAll = true; $("#show-all").checked = true;
      state.pos = "ALL"; $$("#pos-chips .chip").forEach((c) => c.classList.toggle("active", c.dataset.pos === "ALL"));
      state.selected = Number(tr.dataset.id);
      showView("market"); renderList();
      $(`.row[data-id="${state.selected}"]`)?.scrollIntoView({ block: "center" });
    }
  });
  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => { if (state.view === "market") renderDetail(); if (state.view === "model") renderModel(); }, 150);
  });

  $("#about-btn").onclick = () => $("#about").showModal();
  if (!store.get("seen_about", false)) { $("#about").showModal(); store.set("seen_about", true); }

  renderHeader();
  renderList();
  renderDetail();
})();
