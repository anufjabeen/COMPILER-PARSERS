const tabs = document.querySelectorAll(".tab");
const tabContents = document.querySelectorAll(".tab-content");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("parse-result");
const conflictsEl = document.getElementById("conflicts");

tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    tabs.forEach((t) => t.classList.remove("active"));
    tabContents.forEach((c) => c.classList.remove("active"));
    tab.classList.add("active");
    document.getElementById(`tab-${tab.dataset.tab}`).classList.add("active");
  });
});

document.getElementById("generate-btn").addEventListener("click", async () => {
  const grammar = document.getElementById("grammar-input").value;
  const startSymbol = document.getElementById("start-symbol").value;
  const parserType = document.getElementById("parser-type").value;
  const inputString = document.getElementById("input-string").value;

  statusEl.textContent = "Generating...";
  resultEl.textContent = "";
  conflictsEl.textContent = "";

  try {
    const res = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ grammar, startSymbol, parserType, inputString }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || "Request failed");
    }
    statusEl.textContent = "Parser generated.";
    renderAll(data);
  } catch (err) {
    statusEl.textContent = "Error: " + err.message;
  }
});

function renderAll(data) {
  const conflictInfo = data.conflictInfo || {};
  const conflictCells = data.actionConflictCells || [];
  renderAugmented(data.augmentedGrammar);
  renderSetTable(data.firstSets, document.getElementById("first-table"));
  renderSetTable(data.followSets, document.getElementById("follow-table"));
  renderCanonical(data.canonicalCollection);
  renderActionTable(data.actionTable, document.getElementById("action-table"), conflictCells);
  renderGotoTable(data.gotoTable, document.getElementById("goto-table"));
  renderConflicts(conflictInfo);
  renderParseResult(data.parsingResult);
  toggleParseTreeTab(false);
  drawParseTree(data.parseTree);
}

function renderAugmented(rules = []) {
  const list = document.getElementById("augmented-list");
  list.innerHTML = "";
  rules.forEach((rule) => {
    const li = document.createElement("li");
    li.textContent = rule;
    list.appendChild(li);
  });
}

function renderSetTable(map, container) {
  if (!map) return;
  const keys = Object.keys(map);
  if (!keys.length) {
    container.innerHTML = "<p>No data</p>";
    return;
  }
  const rows = keys
    .map(
      (k) =>
        `<tr><th>${k}</th><td>${Array.isArray(map[k]) ? map[k].join(", ") : map[k]}</td></tr>`
    )
    .join("");
  container.innerHTML = `<table><tbody>${rows}</tbody></table>`;
}

function renderCanonical(states = []) {
  const container = document.getElementById("canonical-list");
  container.innerHTML = "";
  states.forEach((state) => {
    const item = document.createElement("div");
    item.className = "accordion-item";
    const header = document.createElement("div");
    header.className = "accordion-header";
    header.innerHTML = `<strong>State ${state.id}</strong> <span class="badge">${Object.keys(
      state.transitions || {}
    ).length} transitions</span>`;
    const body = document.createElement("div");
    body.className = "accordion-body";

    const itemsList = (state.items || [])
      .map((it) => `<div class="list-item">${it}</div>`)
      .join("");
    const trans = Object.entries(state.transitions || {})
      .map(([sym, tgt]) => `<span class="badge">${sym} → ${tgt}</span>`)
      .join(" ");
    body.innerHTML = `<div>${itemsList}</div><div style="margin-top:8px;">${trans}</div>`;

    header.addEventListener("click", () => {
      body.classList.toggle("open");
    });

    item.appendChild(header);
    item.appendChild(body);
    container.appendChild(item);
  });
}

function renderActionTable(table = {}, container, conflictCells = []) {
  const conflictSet = new Set(conflictCells.map((c) => `${c.state}::${c.symbol}`));
  const states = Object.keys(table);
  const terminals = Array.from(
    new Set(states.flatMap((s) => Object.keys(table[s] || {})))
  ).sort();
  let header = `<tr><th>State</th>${terminals.map((t) => `<th>${t}</th>`).join("")}</tr>`;
  let body = states
    .map((s) => {
      const cells = terminals
        .map((t) => {
          const val = table[s]?.[t] || "";
          let cls = "";
          if (val.startsWith("s")) cls = "action-shift";
          if (val.startsWith("r")) cls = "action-reduce";
          if (val === "acc") cls = "action-accept";
          const isConflict = conflictSet.has(`${s}::${t}`);
          const conflictClass = isConflict ? " action-conflict" : "";
          return `<td class="${cls}${conflictClass}">${val}</td>`;
        })
        .join("");
      return `<tr><th>${s}</th>${cells}</tr>`;
    })
    .join("");
  container.innerHTML = `<table><thead>${header}</thead><tbody>${body}</tbody></table>`;
}

function renderGotoTable(table = {}, container) {
  const states = Object.keys(table);
  const nonterms = Array.from(
    new Set(states.flatMap((s) => Object.keys(table[s] || {})))
  ).sort();
  let header = `<tr><th>State</th>${nonterms.map((t) => `<th>${t}</th>`).join("")}</tr>`;
  let body = states
    .map((s) => {
      const cells = nonterms.map((nt) => `<td>${table[s]?.[nt] ?? ""}</td>`).join("");
      return `<tr><th>${s}</th>${cells}</tr>`;
    })
    .join("");
  container.innerHTML = `<table><thead>${header}</thead><tbody>${body}</tbody></table>`;
}

function renderConflicts(conflictInfo = {}) {
  if (!conflictInfo.hasConflict) {
    conflictsEl.textContent = "No conflicts detected.";
    conflictsEl.style.color = "";
    return;
  }
  conflictsEl.textContent = conflictInfo.summary || "Conflict detected.";
  conflictsEl.style.color = "var(--danger)";
}

function renderParseResult(res = {}) {
  if (!res) return;
  resultEl.textContent = res.message || "";
  resultEl.className = "parse-result " + (res.accepted ? "success" : "error");
}

function toggleParseTreeTab(disable) {
  const tab = document.querySelector('.tab[data-tab="parse-tree"]');
  const content = document.getElementById("tab-parse-tree");
  if (!tab || !content) return;
  tab.classList.remove("disabled");
}

function drawParseTree(treeData) {
  const svg = d3.select("#parse-tree-svg");
  svg.selectAll("*").remove();
  if (!treeData) {
    svg.append("text").attr("x", 20).attr("y", 20).text("No parse tree available.");
    return;
  }

  const width = svg.node().clientWidth;
  const height = svg.node().clientHeight;
  const g = svg.append("g");

  const zoom = d3.zoom().on("zoom", (event) => {
    g.attr("transform", event.transform);
  });
  svg.call(zoom);

  const root = d3.hierarchy(treeData);
  const treeLayout = d3.tree().size([height - 40, width - 120]);
  treeLayout(root);

  g.selectAll(".link")
    .data(root.links())
    .enter()
    .append("path")
    .attr("class", "link")
    .attr("d", d3.linkHorizontal().x((d) => d.y).y((d) => d.x));

  const node = g
    .selectAll(".node")
    .data(root.descendants())
    .enter()
    .append("g")
    .attr("class", "node")
    .attr("transform", (d) => `translate(${d.y},${d.x})`);

  node.each(function (d) {
    const isEpsilon = d.data.symbol === "ε";
    const isNonTerminal = d.children && d.children.length > 0;
    const group = d3.select(this);
    if (isNonTerminal) {
      const w = 40;
      const h = 24;
      group
        .append("rect")
        .attr("x", -w / 2)
        .attr("y", -h / 2)
        .attr("width", w)
        .attr("height", h)
        .attr("rx", 6)
        .attr("ry", 6)
        .attr("class", "node-rect");
    } else {
      group.append("circle").attr("r", 14).attr("class", isEpsilon ? "node-epsilon" : "node-terminal");
    }
    group
      .append("text")
      .attr("dy", isNonTerminal ? 5 : 4)
      .attr("text-anchor", "middle")
      .attr("class", isEpsilon ? "node-epsilon-text" : "")
      .text(d.data.symbol);
  });

  // Center the tree within the viewport
  const bbox = g.node().getBBox();
  const offsetX = width / 2 - (bbox.x + bbox.width / 2);
  const offsetY = height / 2 - (bbox.y + bbox.height / 2);
  const initial = d3.zoomIdentity.translate(offsetX, offsetY);
  svg.call(zoom.transform, initial);
}

