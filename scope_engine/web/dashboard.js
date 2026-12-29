(() => {
  "use strict";
  const dataNode = document.getElementById("scope-data");
  const encoded = dataNode ? dataNode.textContent.trim() : "";
  if (!encoded) return;
  const bytes = Uint8Array.from(atob(encoded), character => character.charCodeAt(0));
  const data = JSON.parse(new TextDecoder().decode(bytes));
  const mission = data.mission;
  const plan = data.plan;
  const report = data.verification;
  const preflight = data.preflight;
  const summary = plan.summary;
  const schedule = Array.isArray(plan.schedule) ? plan.schedule : [];
  const unplanned = Array.isArray(plan.unplanned) ? plan.unplanned : [];
  const requests = Array.isArray(mission.requests) ? mission.requests : [];
  const satellites = Array.isArray(mission.satellites) ? mission.satellites : [];
  const scheduleByRequest = new Map(schedule.map(row => [row.request_id, row]));
  const unplannedByRequest = new Map(unplanned.map(row => [row.request_id, row]));
  const number = value => new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(Number(value) || 0);
  const percent = value => (Math.max(0, Number(value) || 0) * 100).toFixed(1) + "%";
  const el = (tag, text, className) => {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  };
  const svg = (tag, attrs = {}) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
    return node;
  };
  const setText = (id, value) => { const node = document.getElementById(id); if (node) node.textContent = value; };
  const showToast = message => {
    const node = document.getElementById("toast");
    node.textContent = message;
    node.classList.add("show");
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(() => node.classList.remove("show"), 2200);
  };
  const dateTime = value => {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value || "—");
    return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(date) + " UTC";
  };
  const dateTick = value => {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" : new Intl.DateTimeFormat(undefined, { month: "short", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "UTC" }).format(date);
  };
  const makeCell = (row, value, className) => {
    const td = el("td");
    const content = el("span", value, className);
    td.append(content);
    row.append(td);
    return td;
  };

  const scheduled = schedule.length;
  const total = requests.length;
  const notScheduled = Math.max(0, total - scheduled);
  const coverage = total ? scheduled / total : 0;
  setText("engine-version", "ENGINE " + (plan.engine_version || "—"));
  setText("horizon-label", dateTick(plan.horizon.start) + " — " + dateTick(plan.horizon.end) + " UTC");
  setText("plan-status", String(plan.status || "unknown").toUpperCase());
  setText("metric-coverage", percent(coverage));
  setText("metric-coverage-detail", scheduled + " of " + total + " requests");
  const coverageTrack = document.getElementById("coverage-track");
  if (coverageTrack) coverageTrack.value = Math.round(coverage * 100);
  setText("metric-score", number(summary.objective_score));
  setText("metric-utilization", percent(summary.horizon_utilization_ratio));
  setText("metric-search", number(plan.solver.search_nodes));
  setText("metric-search-detail", "of " + number(plan.solver.max_search_nodes) + " nodes");

  const mandatoryMissing = unplanned.filter(row => row.mandatory).length;
  const statusStrip = document.getElementById("status-strip");
  if (!report.valid || mandatoryMissing > 0 || plan.status !== "optimal") {
    statusStrip.classList.add("warning");
    setText("status-title", "REVIEW REQUIRED");
    setText("status-description", report.valid ? "The result passed consistency checks, but mission requests remain unplanned or solver certainty is limited." : "The supplied plan did not pass independent verification.");
    setText("status-side", "ATTENTION");
    document.querySelector(".status-icon").textContent = "!";
  } else {
    setText("status-title", "PLAN VERIFIED");
    setText("status-description", "The saved plan is consistent with the supplied mission and opportunity windows.");
    setText("status-side", "INDEPENDENT CHECK");
  }

  const donut = document.getElementById("coverage-donut");
  const circumference = 2 * Math.PI * 57;
  const scheduledRatio = total ? scheduled / total : 0;
  const unplannedRatio = total ? notScheduled / total : 0;
  const donutSvg = svg("svg", { viewBox: "0 0 160 160", role: "img", "aria-label": scheduled + " scheduled and " + notScheduled + " unplanned requests" });
  donutSvg.append(svg("circle", { class: "donut-track", cx: 80, cy: 80, r: 57 }));
  donutSvg.append(svg("circle", { class: "donut-scheduled", cx: 80, cy: 80, r: 57, transform: "rotate(-90 80 80)", "stroke-dasharray": (circumference * scheduledRatio) + " " + circumference }));
  if (notScheduled) donutSvg.append(svg("circle", { class: "donut-unplanned", cx: 80, cy: 80, r: 57, transform: "rotate(" + (-90 + 360 * scheduledRatio) + " 80 80)", "stroke-dasharray": (circumference * unplannedRatio) + " " + circumference }));
  const center = svg("text", { x: 80, y: 77, class: "donut-center" }); center.textContent = percent(coverage); donutSvg.append(center);
  const caption = svg("text", { x: 80, y: 94, class: "donut-caption" }); caption.textContent = "COVERAGE"; donutSvg.append(caption);
  donut.replaceChildren(donutSvg);
  const legend = document.getElementById("coverage-legend");
  [["SCHEDULED", scheduled, "legend-swatch"], ["UNPLANNED", notScheduled, "legend-swatch unplanned"]].forEach(([label, value, cls]) => {
    const item = el("div", null, "legend-item");
    item.append(el("i", null, cls));
    const copy = el("div"); copy.append(el("span", label)); copy.append(el("b", value)); item.append(copy); legend.append(item);
  });

  const resourceNode = document.getElementById("resource-chart");
  const resourceSvg = svg("svg", { viewBox: "0 0 520 " + Math.max(120, satellites.length * 57 + 22), role: "img", "aria-label": "Satellite resource utilization chart" });
  if (!satellites.length) resourceNode.append(el("div", "No satellites defined.", "empty-state"));
  else satellites.forEach((sat, index) => {
    const usage = plan.satellite_utilization[sat.id] || {};
    const y = 19 + index * 57;
    const name = svg("text", { x: 0, y: y + 9, class: "chart-label" }); name.textContent = sat.id; resourceSvg.append(name);
    const time = Math.max(0, Math.min(1, Number(usage.time_utilization_ratio) || 0));
    resourceSvg.append(svg("rect", { x: 126, y: y - 1, width: 260, height: 9, rx: 4, class: "chart-track" }));
    resourceSvg.append(svg("rect", { x: 126, y: y - 1, width: 260 * time, height: 9, rx: 4, class: "bar-time" }));
    const timeLabel = svg("text", { x: 398, y: y + 8, class: "chart-value" }); timeLabel.textContent = percent(time); resourceSvg.append(timeLabel);
    const energy = usage.energy_utilization_ratio === null ? null : Math.max(0, Math.min(1, Number(usage.energy_utilization_ratio) || 0));
    resourceSvg.append(svg("rect", { x: 126, y: y + 16, width: 260, height: 6, rx: 3, class: "chart-track" }));
    if (energy !== null) resourceSvg.append(svg("rect", { x: 126, y: y + 16, width: 260 * energy, height: 6, rx: 3, class: "bar-energy" }));
    const energyLabel = svg("text", { x: 398, y: y + 23, class: "chart-label" }); energyLabel.textContent = energy === null ? "Energy —" : percent(energy) + " energy"; resourceSvg.append(energyLabel);
  });
  if (satellites.length) resourceNode.append(resourceSvg);

  const priorityCounts = [1, 2, 3, 4, 5].map(priority => requests.filter(item => item.priority === priority).length);
  const prioritySvg = svg("svg", { viewBox: "0 0 520 180", role: "img", "aria-label": "Number of requests at each priority from one to five" });
  priorityCounts.forEach((count, index) => {
    const y = 13 + index * 32;
    const label = svg("text", { x: 0, y: y + 10, class: "chart-label" }); label.textContent = "P" + (index + 1); prioritySvg.append(label);
    prioritySvg.append(svg("rect", { x: 43, y, width: 365, height: 13, rx: 6, class: "chart-track" }));
    const width = priorityCounts[index] ? 365 * count / Math.max(1, ...priorityCounts) : 0;
    prioritySvg.append(svg("rect", { x: 43, y, width, height: 13, rx: 6, class: "priority-" + (index + 1) }));
    const value = svg("text", { x: 426, y: y + 11, class: "chart-value" }); value.textContent = String(count); prioritySvg.append(value);
  });
  document.getElementById("priority-chart").append(prioritySvg);

  const preflightStatus = document.getElementById("preflight-state");
  const ready = preflight.status === "ready";
  preflightStatus.classList.toggle("blocked", !ready);
  preflightStatus.append(el("span", ready ? "✓" : "!", "state-mark"));
  const preflightCopy = el("div"); preflightCopy.append(el("strong", ready ? "STATIC SCREENING READY" : "MANDATORY BLOCKER FOUND")); preflightCopy.append(el("small", ready ? "All mandatory requests have eligible candidates." : preflight.mandatory_blockers.length + " mandatory requests lack eligible candidates.")); preflightStatus.append(preflightCopy);
  const pf = preflight.summary;
  [["ELIGIBLE WINDOWS", pf.eligible_opportunity_windows], ["REQUESTS WITH OPTIONS", pf.requests_with_eligible_opportunities], ["MANDATORY BLOCKERS", pf.mandatory_requests_blocked]].forEach(([label, value]) => {
    const cell = el("div", null, "preflight-stat"); cell.append(el("b", value)); cell.append(el("span", label)); document.getElementById("preflight-stats").append(cell);
  });

  setText("satellite-count", satellites.length + " SATELLITES");
  const roster = document.getElementById("satellite-roster");
  satellites.forEach(sat => {
    const usage = plan.satellite_utilization[sat.id] || {};
    const tile = el("article", null, "satellite-tile");
    const top = el("div", null, "satellite-tile-top"); top.append(el("span", sat.id, "satellite-code")); top.append(el("span", (usage.observations || 0) + " OBS", "satellite-status")); tile.append(top);
    tile.append(el("div", number(usage.scheduled_seconds || 0) + " scheduled seconds • " + percent(usage.time_utilization_ratio || 0) + " time use", "satellite-meta"));
    const meter = el("progress", null, "satellite-meter"); meter.max = 1; meter.value = Math.min(1, Number(usage.time_utilization_ratio) || 0); meter.setAttribute("aria-label", sat.id + " time utilization"); tile.append(meter); roster.append(tile);
  });
  if (!satellites.length) roster.append(el("div", "No satellites defined.", "empty-state"));

  const satelliteFilter = document.getElementById("timeline-satellite");
  satellites.forEach(sat => { const option = el("option", sat.id); option.value = sat.id; satelliteFilter.append(option); });
  function renderTimeline() {
    const selected = satelliteFilter.value;
    const visibleSatellites = satellites.filter(sat => selected === "all" || sat.id === selected);
    const root = document.getElementById("timeline-chart"); root.replaceChildren();
    if (!schedule.length || !visibleSatellites.length) { root.append(el("div", "No scheduled observations to display.", "empty-state")); return; }
    const start = Date.parse(plan.horizon.start), end = Date.parse(plan.horizon.end), span = Math.max(1, end - start);
    const width = 980, left = 150, right = 22, plotWidth = width - left - right, rowHeight = 54, top = 27;
    const height = top + visibleSatellites.length * rowHeight + 31;
    const chart = svg("svg", { viewBox: "0 0 " + width + " " + height, role: "img", "aria-label": "Observation schedule timeline arranged by satellite" });
    for (let tick = 0; tick <= 4; tick++) {
      const x = left + plotWidth * tick / 4;
      chart.append(svg("line", { x1: x, y1: 10, x2: x, y2: height - 23, class: "timeline-gridline" }));
      const label = svg("text", { x, y: height - 6, class: "timeline-axis", "text-anchor": tick === 0 ? "start" : tick === 4 ? "end" : "middle" }); label.textContent = dateTick(new Date(start + span * tick / 4).toISOString()); chart.append(label);
    }
    visibleSatellites.forEach((sat, laneIndex) => {
      const y = top + laneIndex * rowHeight;
      chart.append(svg("rect", { x: 0, y: y - 15, width, height: 42, rx: 8, class: "timeline-lane" }));
      const label = svg("text", { x: 0, y: y + 9, class: "timeline-lane-label" }); label.textContent = sat.id; chart.append(label);
      schedule.filter(item => item.satellite_id === sat.id).forEach(item => {
        const x = left + (Date.parse(item.start) - start) / span * plotWidth;
        const barWidth = Math.max(4, (Date.parse(item.end) - Date.parse(item.start)) / span * plotWidth);
        const rect = svg("rect", { x, y: y - 7, width: Math.min(barWidth, left + plotWidth - x), height: 25, rx: 6, class: "timeline-bar" + (item.mandatory ? " mandatory" : "") });
        const title = svg("title"); title.textContent = item.request_id + " • " + item.target_id + " • " + dateTime(item.start); rect.append(title); chart.append(rect);
        if (barWidth > 54) { const txt = svg("text", { x: x + 7, y: y + 9, class: "timeline-bar-label" }); txt.textContent = item.request_id; chart.append(txt); }
      });
    });
    root.append(chart);
  }
  satelliteFilter.addEventListener("change", () => { renderTimeline(); renderScheduleTable(); });
  renderTimeline();
  setText("timeline-insight", schedule.length + " observations are allocated across " + satellites.length + " satellites. All timeline values are displayed in UTC.");

  const scheduleBody = document.getElementById("schedule-table-body");
  const scheduleSearch = document.getElementById("schedule-search");
  let scheduleSortKey = "start";
  let scheduleSortDirection = "asc";
  const scheduleSortButtons = [...document.querySelectorAll("[data-schedule-sort]")];
  const scheduleSortValue = {
    start: row => Date.parse(row.start),
    request: row => row.request_id,
    satellite: row => row.satellite_id,
    duration: row => Number(row.duration_seconds) || 0,
    utility: row => Number(row.utility_score) || 0,
    type: row => row.mandatory ? 1 : 0
  };
  function updateScheduleSortState() {
    scheduleSortButtons.forEach(button => {
      const active = button.dataset.scheduleSort === scheduleSortKey;
      button.setAttribute("aria-pressed", String(active));
      button.dataset.sortIndicator = active ? (scheduleSortDirection === "asc" ? "↑" : "↓") : "";
      const heading = button.closest("th");
      if (heading) heading.setAttribute("aria-sort", active ? (scheduleSortDirection === "asc" ? "ascending" : "descending") : "none");
    });
  }
  scheduleSortButtons.forEach(button => button.addEventListener("click", () => {
    const selected = button.dataset.scheduleSort;
    if (selected === scheduleSortKey) {
      scheduleSortDirection = scheduleSortDirection === "asc" ? "desc" : "asc";
    } else {
      scheduleSortKey = selected;
      scheduleSortDirection = "asc";
    }
    updateScheduleSortState();
    renderScheduleTable();
  }));
  updateScheduleSortState();
  function renderScheduleTable() {
    const query = (scheduleSearch.value || "").trim().toLowerCase();
    const satellite = satelliteFilter.value;
    const multiplier = scheduleSortDirection === "asc" ? 1 : -1;
    const visible = schedule.filter(row =>
      (satellite === "all" || row.satellite_id === satellite) &&
      (row.request_id + " " + row.target_id + " " + row.satellite_id).toLowerCase().includes(query)
    ).sort((left, right) => {
      const a = scheduleSortValue[scheduleSortKey](left);
      const b = scheduleSortValue[scheduleSortKey](right);
      const compared = typeof a === "number" && typeof b === "number"
        ? a - b
        : String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" });
      return compared === 0 ? left.start.localeCompare(right.start) : compared * multiplier;
    });
    scheduleBody.replaceChildren();
    visible.forEach(item => {
      const row = document.createElement("tr");
      makeCell(row, dateTime(item.start));
      const requestCell = document.createElement("td");
      requestCell.append(el("span", item.request_id, "table-primary"));
      requestCell.append(el("span", item.target_id, "table-secondary"));
      row.append(requestCell);
      makeCell(row, item.satellite_id, "table-primary");
      makeCell(row, number(item.duration_seconds) + " sec");
      makeCell(row, number(item.utility_score));
      makeCell(row, item.mandatory ? "MANDATORY" : "STANDARD", item.mandatory ? "mandatory-pill" : "table-secondary");
      scheduleBody.append(row);
    });
    if (!visible.length) {
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.colSpan = 6;
      cell.className = "empty-state";
      cell.textContent = "No scheduled observations match these filters.";
      row.append(cell);
      scheduleBody.append(row);
    }
    setText("schedule-table-count", "Showing " + visible.length + " of " + schedule.length + " scheduled observations");
    setText("schedule-summary", schedule.length + " observations • " + percent(coverage) + " request coverage");
  }
  scheduleSearch.addEventListener("input", renderScheduleTable);
  renderScheduleTable();
  const requestBody = document.getElementById("request-table-body");
  const requestSearch = document.getElementById("request-search");
  const statusFilter = document.getElementById("request-status");
  function renderRequests() {
    const query = (requestSearch.value || "").trim().toLowerCase();
    const status = statusFilter.value;
    requestBody.replaceChildren();
    const ordered = [...requests].sort((a, b) => a.id.localeCompare(b.id));
    const visible = ordered.filter(request => {
      const row = scheduleByRequest.get(request.id);
      const matchedStatus = status === "all" || (status === "scheduled" ? Boolean(row) : !row);
      return matchedStatus && (request.id + " " + request.target_id).toLowerCase().includes(query);
    });
    visible.forEach(request => {
      const row = document.createElement("tr");
      const cell = document.createElement("td"); cell.append(el("span", request.id, "table-primary")); cell.append(el("span", request.target_id, "table-secondary")); row.append(cell);
      makeCell(row, "P" + request.priority, "priority-pill");
      const required = document.createElement("td"); required.append(el("span", request.mandatory ? "MANDATORY" : "STANDARD", request.mandatory ? "mandatory-pill" : "table-secondary")); row.append(required);
      const assigned = scheduleByRequest.get(request.id);
      makeCell(row, assigned ? "SCHEDULED" : "UNPLANNED", "status-pill " + (assigned ? "scheduled" : "unplanned"));
      const detail = assigned ? assigned.satellite_id : (unplannedByRequest.get(request.id) || {}).reason || "Not assigned";
      makeCell(row, detail);
      requestBody.append(row);
    });
    if (!visible.length) { const row = document.createElement("tr"); const cell = document.createElement("td"); cell.colSpan = 5; cell.className = "empty-state"; cell.textContent = "No requests match these filters."; row.append(cell); requestBody.append(row); }
    setText("request-table-count", "Showing " + visible.length + " of " + requests.length + " requests");
    setText("request-count", requests.length + " REQUESTS");
  }
  requestSearch.addEventListener("input", renderRequests);
  statusFilter.addEventListener("change", renderRequests);
  renderRequests();

  const timelineSelect = document.getElementById("timeline-satellite");
  function renderUnplanned() {
    const root = document.getElementById("unplanned-list"); root.replaceChildren();
    setText("unplanned-count", unplanned.length + " REQUESTS");
    if (!unplanned.length) { root.append(el("div", "All mission requests are included in the current schedule.", "empty-state")); return; }
    unplanned.forEach(item => {
      const row = el("div", null, "finding-row");
      const left = el("div"); left.append(el("strong", item.request_id + "  /  " + item.target_id)); left.append(el("small", item.mandatory ? "Mandatory request" : "Standard request"));
      row.append(left); row.append(el("span", item.reason.replaceAll("_", " "), "finding-reason")); root.append(row);
    });
  }
  renderUnplanned();

  setText("assurance-status", report.valid ? "✓ VERIFIED" : "! INVALID");
  setText("assurance-summary", report.valid ? "No semantic inconsistencies were found between the supplied plan and mission." : "The verification report contains semantic errors.");
  const assuranceNumbers = document.getElementById("assurance-numbers");
  [["CHECKS FAILED", report.summary.errors], ["OBSERVATIONS", report.summary.scheduled_observations], ["MANDATORY COVERED", report.summary.mandatory_requests_scheduled + "/" + report.summary.mandatory_requests]].forEach(([label, value]) => {
    const item = el("div", null, "assurance-number"); item.append(document.createTextNode(label + " ")); item.append(el("b", value)); assuranceNumbers.append(item);
  });
  setText("solver-status", plan.status === "optimal" ? "Optimality proven" : String(plan.status).toUpperCase());
  setText("solver-detail", number(plan.solver.search_nodes) + " search nodes used from a budget of " + number(plan.solver.max_search_nodes) + ". " + (plan.solver.optimality_proven ? "The search completed with an optimality proof." : "The search budget did not establish optimality."));
  const solverMeter = document.getElementById("solver-meter");
  solverMeter.max = 1;
  solverMeter.value = Math.min(1, Number(plan.solver.search_budget_utilization_ratio) || 0);

  const buttons = [...document.querySelectorAll("[data-tab]")];
  const activateTab = button => {
    const target = button.dataset.tab;
    buttons.forEach(other => {
      const active = other === button;
      other.classList.toggle("active", active);
      other.setAttribute("aria-selected", String(active));
      other.tabIndex = active ? 0 : -1;
    });
    document.querySelectorAll(".tab-panel").forEach(panel => {
      const active = panel.id === "panel-" + target;
      panel.hidden = !active;
      panel.classList.toggle("active", active);
    });
  };
  buttons.forEach((button, index) => {
    button.tabIndex = button.classList.contains("active") ? 0 : -1;
    button.addEventListener("click", () => activateTab(button));
    button.addEventListener("keydown", event => {
      let nextIndex = index;
      if (event.key === "ArrowRight") nextIndex = (index + 1) % buttons.length;
      else if (event.key === "ArrowLeft") nextIndex = (index - 1 + buttons.length) % buttons.length;
      else if (event.key === "Home") nextIndex = 0;
      else if (event.key === "End") nextIndex = buttons.length - 1;
      else return;
      event.preventDefault();
      activateTab(buttons[nextIndex]);
      buttons[nextIndex].focus();
    });
  });
  document.getElementById("theme-toggle").addEventListener("click", event => {
    const root = document.documentElement;
    const light = root.dataset.theme !== "light";
    root.dataset.theme = light ? "light" : "dark";
    event.currentTarget.setAttribute("aria-label", light ? "Switch to dark theme" : "Switch to light theme");
  });
  document.getElementById("download-csv").addEventListener("click", () => {
    const fields = ["request_id","target_id","satellite_id","start","end","duration_seconds","priority","elevation_deg","cloud_cover","slew_deg","quality","energy_units","mandatory","utility_score"];
    const quote = value => '"' + String(value ?? "").replaceAll('"', '""') + '"';
    const csv = [fields.join(","), ...schedule.map(row => fields.map(field => quote(row[field])).join(","))].join("\r\n");
    const url = URL.createObjectURL(new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8" }));
    const link = el("a"); link.href = url; link.download = "scope-schedule.csv"; document.body.append(link); link.click(); link.remove();
    URL.revokeObjectURL(url); showToast("Schedule CSV prepared for download.");
  });
  const downloadBtn = document.getElementById("download-csv");
  if (downloadBtn) downloadBtn.disabled = schedule.length === 0;
  setText("schedule-summary", scheduled + " observations • " + percent(coverage) + " request coverage");
})();