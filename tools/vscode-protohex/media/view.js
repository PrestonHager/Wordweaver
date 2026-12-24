// view.js
//
// The webview side: draws the hex grid, the field tree, and the details for the selected field.
//
// Compressed payloads can be shown decompressed, in place. So the grid shows "display" bytes: the file's bytes,
// with each opened payload's compressed bytes swapped for its decompressed ones.
// Every node keeps its own start and end (file offsets, or payload offsets for virtual nodes),
// plus ds and de, where it sits in the display bytes.

(function () {
  const vscode = acquireVsCodeApi();
  const COLS = 16;
  const ROW_H = 20;
  // Node kinds that stand for a whole field, as opposed to its tag, length, or value bytes.
  const FIELD_KINDS = new Set(["field", "header", "crc", "error", "group"]);
  // How each display byte is stored: as is, still compressed, or decompressed by us.
  const PLAIN = 0;
  const ZIPPED = 1;
  const UNZIPPED = 2;

  const $ = (id) => document.getElementById(id);
  const hexScroll = $("hexScroll");
  const spacer = $("hexSpacer");
  const tree = $("tree");
  const details = $("details");
  const tooltip = $("tooltip");

  let fileBytes = new Uint8Array();
  let bytes = new Uint8Array();
  let nodes = [];
  // Ids of the nodes that hold a decompressed payload.
  let zones = [];
  // The zones shown decompressed right now, in file order.
  let shown = [];
  // The display bytes in runs: { d, len, file } for file bytes, or { d, len, zone } for decompressed ones.
  let segs = [];
  let leafAt = new Int32Array();
  let stateAt = new Uint8Array();
  let problems = [];
  let selected = -1;
  let hovered = -1;
  let caret = -1;
  let problemIndex = -1;
  // Which tree rows are expanded, by path, so a reload keeps them open.
  const expanded = new Set(["0"]);
  // Which compressed payloads are shown decompressed, by path, so a reload keeps them open too.
  const opened = new Set();

  $("reload").onclick = () => vscode.postMessage({ type: "reload" });
  $("spec").onclick = () => vscode.postMessage({ type: "pickSpec" });
  $("nextProblem").onclick = () => {
    if (!problems.length) return;
    problemIndex = (problemIndex + 1) % problems.length;
    select(problems[problemIndex], true);
  };
  $("inflate").onclick = () => {
    const all = zones.every(isOpen);
    setOpen(zones, !all);
  };

  window.addEventListener("message", (event) => {
    const msg = event.data;
    if (msg.type !== "data") return;
    load(msg);
  });

  function load(msg) {
    $("spec").textContent = msg.specName || "Choose spec";
    if (msg.error) {
      $("status").textContent = msg.error;
      $("status").className = "bad";
    }
    fileBytes = msg.bytes ? fromBase64(msg.bytes) : new Uint8Array();
    // First, flatten the tree so every node has an id and knows its parent.
    nodes = [];
    zones = [];
    problems = [];
    if (msg.tree) walk(msg.tree, -1, 0, "0", -1);
    // Forget opened payloads that aren't in the file anymore.
    const paths = new Set(zones.map((z) => nodes[z].path));
    for (const p of [...opened]) if (!paths.has(p)) opened.delete(p);
    $("nextProblem").disabled = !problems.length;
    problemIndex = -1;
    // Keep the selection on the same path after a reload, if it's still there.
    const oldPath = selected >= 0 && selected < nodes.length ? nodes[selected].path : undefined;
    selected = -1;
    hovered = -1;
    layout();
    if (caret >= bytes.length) caret = -1;
    if (!msg.error) updateStatus();
    renderTree();
    const again = oldPath && nodes.find((n) => n.path === oldPath);
    if (again) select(again.id, false);
    else { renderRows(); renderDetails(); }
  }

  function walk(node, parent, depth, path, zone) {
    const id = nodes.length;
    const flat = { ...node, id, parent, depth, path, zone, children: [] };
    if (node.inflated) {
      flat.raw = fromBase64(node.inflated);
      delete flat.inflated;
      zones.push(id);
    }
    nodes.push(flat);
    if (parent >= 0) nodes[parent].children.push(id);
    if (node.problem) problems.push(id);
    // Everything under a decompressed payload belongs to it.
    const childZone = node.inflated ? id : zone;
    (node.children || []).forEach((child, i) => walk(child, id, depth + 1, `${path}.${i}`, childZone));
  }

  function fromBase64(text) {
    return Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
  }

  function isOpen(zone) {
    return opened.has(nodes[zone].path);
  }

  // A node is visible in the grid unless it came out of a payload that's still shown compressed.
  function isVisible(id) {
    return !nodes[id].virtual || (nodes[id].zone >= 0 && isOpen(nodes[id].zone));
  }

  // Build the display bytes, and work out where every node lands in them.
  function layout() {
    shown = zones.filter(isOpen).sort((a, b) => nodes[a].start - nodes[b].start);
    segs = [];
    let filePos = 0;
    let d = 0;
    for (const z of shown) {
      const n = nodes[z];
      if (n.start > filePos) {
        segs.push({ d, len: n.start - filePos, file: filePos });
        d += n.start - filePos;
      }
      n.dz = d;
      segs.push({ d, len: n.raw.length, zone: z });
      d += n.raw.length;
      filePos = n.end;
    }
    if (filePos < fileBytes.length) {
      segs.push({ d, len: fileBytes.length - filePos, file: filePos });
      d += fileBytes.length - filePos;
    }
    bytes = new Uint8Array(d);
    stateAt = new Uint8Array(d);
    for (const s of segs) {
      if (s.zone !== undefined) {
        bytes.set(nodes[s.zone].raw, s.d);
        stateAt.fill(UNZIPPED, s.d, s.d + s.len);
      } else {
        bytes.set(fileBytes.subarray(s.file, s.file + s.len), s.d);
      }
    }
    // Compressed bytes that are still compressed get marked too.
    for (const z of zones) {
      if (isOpen(z)) continue;
      const n = nodes[z];
      stateAt.fill(ZIPPED, toDisplay(n.start), toDisplay(n.end));
    }
    for (const n of nodes) {
      if (n.virtual) {
        const visible = isVisible(n.id);
        n.ds = visible ? nodes[n.zone].dz + n.start : -1;
        n.de = visible ? nodes[n.zone].dz + n.end : -1;
      } else {
        n.ds = toDisplay(n.start);
        n.de = toDisplay(n.end);
      }
    }
    // Then mark each byte with the deepest node covering it. Children come after parents, so they win.
    leafAt = new Int32Array(bytes.length).fill(-1);
    for (const n of nodes) {
      if (n.ds < 0) continue;
      for (let i = n.ds; i < n.de && i < bytes.length; i++) leafAt[i] = n.id;
    }
    spacer.style.height = `${Math.ceil(bytes.length / COLS) * ROW_H}px`;
    const all = zones.length && zones.every(isOpen);
    $("inflate").disabled = !zones.length;
    $("inflate").textContent = all ? "Show compressed" : "Decompress all";
    $("inflate").title = zones.length ? `${zones.length} compressed payload${zones.length === 1 ? "" : "s"} in this file` : "Nothing in this file is compressed";
  }

  // Where a file offset lands in the display bytes. An offset inside an opened payload stretches over its decompressed bytes.
  function toDisplay(x) {
    let shift = 0;
    for (const z of shown) {
      const n = nodes[z];
      if (x <= n.start) break;
      if (x >= n.end) {
        shift += n.raw.length - (n.end - n.start);
        continue;
      }
      return n.start + shift + Math.min(x - n.start, n.raw.length);
    }
    return x + shift;
  }

  // Where a display byte came from: { file } for a byte in the file, or { zone, off } for a decompressed one.
  function originOf(i) {
    for (const s of segs) {
      if (i >= s.d && i < s.d + s.len) return s.zone !== undefined ? { zone: s.zone, off: i - s.d } : { file: s.file + i - s.d };
    }
    return { file: i };
  }

  // Back from an origin to a display byte, for keeping the caret in place when payloads open and close.
  function displayOf(origin) {
    if (origin.zone !== undefined) return isOpen(origin.zone) ? nodes[origin.zone].dz + origin.off : nodes[origin.zone].ds;
    for (const z of shown) {
      const n = nodes[z];
      if (origin.file >= n.start && origin.file < n.end) return n.dz;
    }
    return toDisplay(origin.file);
  }

  // The payload a display byte belongs to, whether it's shown compressed or not.
  function zoneAtByte(i) {
    if (i < 0 || i >= bytes.length || stateAt[i] === PLAIN) return -1;
    const origin = originOf(i);
    if (origin.zone !== undefined) return origin.zone;
    return zones.find((z) => origin.file >= nodes[z].start && origin.file < nodes[z].end) ?? -1;
  }

  function setOpen(ids, open) {
    const origin = caret >= 0 ? originOf(caret) : undefined;
    for (const z of ids) {
      if (open) opened.add(nodes[z].path);
      else opened.delete(nodes[z].path);
    }
    layout();
    caret = origin ? displayOf(origin) : -1;
    updateStatus();
    if (selected >= 0) select(selected, true, true);
    else { renderTree(); renderRows(); renderDetails(); }
  }

  function updateStatus() {
    let covered = 0;
    for (let i = 0; i < leafAt.length; i++) if (leafAt[i] > 0) covered++;
    const extra = bytes.length - fileBytes.length;
    $("status").textContent = `${fileBytes.length} bytes` +
      (shown.length ? ` (+${extra} decompressed in ${shown.length} payload${shown.length === 1 ? "" : "s"})` : "") +
      ` · ${problems.length} problem${problems.length === 1 ? "" : "s"}` +
      (covered < bytes.length ? ` · ${bytes.length - covered} bytes not covered` : "");
    $("status").className = problems.length ? "bad" : "";
  }

  // The field a byte belongs to, skipping past its tag, length, and value leaves.
  function fieldOf(id) {
    while (id > 0 && !FIELD_KINDS.has(nodes[id].kind)) id = nodes[id].parent;
    return id;
  }

  // The nearest node that's in the grid right now, for a node inside a payload that's shown compressed.
  function visibleOf(id) {
    while (id > 0 && !isVisible(id)) id = nodes[id].parent;
    return id;
  }

  // Same field name, same color, wherever it shows up.
  function hue(key) {
    let h = 0;
    for (let i = 0; i < key.length; i++) h = (h * 31 + key.charCodeAt(i)) >>> 0;
    return h % 360;
  }

  function colorOf(id) {
    const field = nodes[fieldOf(id)];
    if (!field) return "";
    if (field.kind === "error" || nodes[id].problem) return "var(--bad-bg)";
    const h = hue(field.key || field.name);
    const kind = nodes[id].kind;
    // Tags and lengths are dimmer, so the values stand out.
    const alpha = kind === "tag" || kind === "len" ? 0.14 : 0.38;
    return `hsla(${h}, 70%, 55%, ${alpha})`;
  }

  // The offset column shows file offsets, or ~offsets into the payload for rows that start in decompressed bytes.
  function offsetLabel(i) {
    const origin = originOf(i);
    if (origin.zone === undefined) return { text: origin.file.toString(16).padStart(8, "0"), cls: "" };
    return { text: `~${origin.off.toString(16).padStart(7, "0")}`, cls: " inflated" };
  }

  // Draw only the rows that are on screen, so big files stay fast.
  function renderRows() {
    const first = Math.max(0, Math.floor(hexScroll.scrollTop / ROW_H) - 5);
    const count = Math.ceil(hexScroll.clientHeight / ROW_H) + 10;
    const last = Math.min(Math.ceil(bytes.length / COLS), first + count);
    const sel = selected >= 0 ? nodes[visibleOf(selected)] : undefined;
    const hov = hovered >= 0 ? nodes[hovered] : undefined;
    const html = [];
    for (let row = first; row < last; row++) {
      const base = row * COLS;
      let hexCells = "";
      let asciiCells = "";
      for (let c = 0; c < COLS; c++) {
        const i = base + c;
        if (i >= bytes.length) {
          hexCells += `<span class="b empty"></span>`;
          continue;
        }
        const id = leafAt[i];
        const cls = ["b"];
        if (sel && i >= sel.ds && i < sel.de) cls.push("sel");
        if (hov && i >= hov.ds && i < hov.de) cls.push("hov");
        if (i === caret) cls.push("caret");
        if (stateAt[i] === ZIPPED) cls.push("zipped");
        else if (stateAt[i] === UNZIPPED) cls.push("unzipped");
        // Mark where each field starts, and where decompressed bytes start and stop, so neighbors stay apart.
        if (id >= 0 && nodes[fieldOf(id)].ds === i) cls.push("start");
        if (stateAt[i] === UNZIPPED && (i === 0 || stateAt[i - 1] !== UNZIPPED)) cls.push("zstart");
        if (stateAt[i] === UNZIPPED && (i + 1 >= bytes.length || stateAt[i + 1] !== UNZIPPED)) cls.push("zend");
        const bg = id >= 0 ? colorOf(id) : "";
        const style = bg ? ` style="background-color:${bg}"` : "";
        const b = bytes[i];
        hexCells += `<span class="${cls.join(" ")}" data-i="${i}"${style}>${b.toString(16).padStart(2, "0")}</span>`;
        const ch = b >= 0x20 && b < 0x7f ? escapeHtml(String.fromCharCode(b)) : "·";
        asciiCells += `<span class="${cls.join(" ")}" data-i="${i}"${style}>${ch}</span>`;
      }
      const off = offsetLabel(base);
      html.push(`<div class="row" style="top:${row * ROW_H}px"><span class="off${off.cls}">${off.text}</span><span class="hexcells">${hexCells}</span><span class="ascii">${asciiCells}</span></div>`);
    }
    spacer.innerHTML = html.join("");
  }

  hexScroll.addEventListener("scroll", () => requestAnimationFrame(renderRows));
  window.addEventListener("resize", () => renderRows());

  hexScroll.addEventListener("mousemove", (e) => {
    const i = byteAt(e.target);
    const id = i >= 0 && leafAt[i] >= 0 ? fieldOf(leafAt[i]) : -1;
    if (id !== hovered) {
      hovered = id;
      renderRows();
    }
    if (id > 0) {
      const leaf = nodes[leafAt[i]];
      const field = nodes[id];
      tooltip.innerHTML = `<b>${escapeHtml(pathName(id))}</b>${field.type ? ` <i>${escapeHtml(field.type)}</i>` : ""}` +
        (leaf !== field ? `<br>${escapeHtml(leaf.name)}: ${escapeHtml(leaf.value || "")}` : field.value ? `<br>${escapeHtml(field.value)}` : "") +
        (field.problem ? `<br><span class="bad">${escapeHtml(field.problem)}</span>` : "") +
        storedNote(i);
      tooltip.style.display = "block";
      tooltip.style.left = `${Math.min(e.clientX + 14, window.innerWidth - tooltip.offsetWidth - 8)}px`;
      tooltip.style.top = `${e.clientY + 16}px`;
    } else {
      tooltip.style.display = "none";
    }
  });
  hexScroll.addEventListener("mouseleave", () => {
    hovered = -1;
    tooltip.style.display = "none";
    renderRows();
  });

  function storedNote(i) {
    const z = zoneAtByte(i);
    if (z < 0) return "";
    const method = nodes[z].compression;
    return stateAt[i] === ZIPPED
      ? `<br><span class="note">Compressed (${escapeHtml(method)}). Double-click to decompress it.</span>`
      : `<br><span class="note">Decompressed from ${escapeHtml(method)}, not the file's bytes. Double-click to show it compressed.</span>`;
  }

  // Clicking a byte selects its field. Clicking the same byte again walks up to the parent.
  // Double-clicking a compressed payload decompresses it in place, and double-clicking it again puts it back.
  // That's read from the click count, since the first click redraws the row and the browser never fires dblclick.
  hexScroll.addEventListener("click", (e) => {
    const i = byteAt(e.target);
    if (i < 0) return;
    const zone = e.detail === 2 ? zoneAtByte(i) : -1;
    if (zone >= 0) {
      caret = i;
      selected = zone;
      setOpen([zone], !isOpen(zone));
      return;
    }
    const again = i === caret;
    caret = i;
    const leaf = leafAt[i];
    if (leaf < 0) { selected = -1; renderRows(); renderDetails(); return; }
    let id = fieldOf(leaf);
    if (again && selected > 0 && isAncestorOrSelf(selected, id) && nodes[selected].parent > 0) id = nodes[selected].parent;
    select(id, false, true);
  });

  // Arrow keys move the caret a byte at a time.
  hexScroll.addEventListener("keydown", (e) => {
    const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -COLS, ArrowDown: COLS };
    if (!(e.key in moves) || !bytes.length) return;
    e.preventDefault();
    caret = Math.max(0, Math.min(bytes.length - 1, (caret < 0 ? 0 : caret) + moves[e.key]));
    const id = leafAt[caret] >= 0 ? fieldOf(leafAt[caret]) : -1;
    if (id >= 0) select(id, true, true);
    else { scrollToByte(caret); renderRows(); renderDetails(); }
  });

  function isAncestorOrSelf(a, b) {
    for (let id = b; id >= 0; id = nodes[id].parent) if (id === a) return true;
    return false;
  }

  function byteAt(el) {
    return el && el.dataset && el.dataset.i !== undefined ? parseInt(el.dataset.i, 10) : -1;
  }

  function select(id, scrollHex, keepCaret) {
    selected = id;
    const real = nodes[visibleOf(id)];
    if (!keepCaret && !(caret >= real.ds && caret < real.de)) caret = real.ds;
    // Open every ancestor in the tree, so the selected row is visible.
    for (let p = nodes[id].parent; p >= 0; p = nodes[p].parent) expanded.add(nodes[p].path);
    renderTree();
    const row = tree.querySelector(`[data-id="${id}"]`);
    if (row) row.scrollIntoView({ block: "nearest" });
    if (scrollHex) scrollToByte(keepCaret && caret >= 0 ? caret : real.ds);
    renderRows();
    renderDetails();
  }

  function scrollToByte(i) {
    const top = Math.floor(i / COLS) * ROW_H;
    if (top < hexScroll.scrollTop || top > hexScroll.scrollTop + hexScroll.clientHeight - ROW_H * 2) {
      hexScroll.scrollTop = Math.max(0, top - hexScroll.clientHeight / 3);
    }
  }

  function renderTree() {
    const html = [];
    const add = (id) => {
      const n = nodes[id];
      const open = expanded.has(n.path);
      const hasKids = n.children.length > 0;
      const swatch = id > 0 ? `<span class="swatch" style="background:${colorOf(id)}"></span>` : "";
      // Compressed payloads get a badge that says how they're shown, and clicking it flips that.
      const badge = n.raw
        ? (isOpen(id)
          ? ` <span class="badge unzipped" data-zone="${id}" title="Shown decompressed. Click to show the compressed bytes.">decompressed</span>`
          : ` <span class="badge zipped" data-zone="${id}" title="Shown as the compressed bytes in the file. Click to decompress it in place.">compressed</span>`)
        : "";
      html.push(
        `<div class="node${id === selected ? " sel" : ""}${n.problem ? " problem" : ""}${n.virtual ? " virtual" : ""}${n.virtual && !isVisible(id) ? " hidden" : ""}" data-id="${id}" style="padding-left:${n.depth * 14 + 4}px">` +
        `<span class="twisty">${hasKids ? (open ? "▾" : "▸") : ""}</span>${swatch}` +
        `<span class="name">${escapeHtml(n.name)}</span>` +
        (n.type ? ` <span class="type">${escapeHtml(n.type)}</span>` : "") + badge +
        (n.value && !(hasKids && open) ? ` <span class="value">${escapeHtml(n.value)}</span>` : "") +
        `</div>`,
      );
      if (open) n.children.forEach(add);
    };
    if (nodes.length) add(0);
    tree.innerHTML = html.join("");
  }

  tree.addEventListener("click", (e) => {
    const badge = e.target.closest(".badge");
    if (badge) {
      const z = parseInt(badge.dataset.zone, 10);
      selected = z;
      setOpen([z], !isOpen(z));
      return;
    }
    const row = e.target.closest(".node");
    if (!row) return;
    const id = parseInt(row.dataset.id, 10);
    const n = nodes[id];
    // The arrow toggles, and clicking an already selected row toggles too.
    if (e.target.classList.contains("twisty") || id === selected) {
      if (expanded.has(n.path)) expanded.delete(n.path);
      else expanded.add(n.path);
    }
    select(id, true);
  });

  function pathName(id) {
    const parts = [];
    for (let p = id; p > 0; p = nodes[p].parent) {
      if (FIELD_KINDS.has(nodes[p].kind)) parts.unshift(nodes[p].name);
    }
    return parts.join(" › ");
  }

  function renderDetails() {
    const rows = [];
    if (selected >= 0) {
      const n = nodes[selected];
      rows.push(["Path", pathName(selected) || n.name]);
      if (n.type) rows.push(["Type", n.type]);
      const range = `0x${n.start.toString(16)}–0x${n.end.toString(16)} (${n.end - n.start} bytes)`;
      rows.push(n.virtual ? ["Range", `${range} of the decompressed payload`] : ["Range", range]);
      if (n.raw) rows.push(["Stored", `${n.compression}, ${n.end - n.start} → ${n.raw.length} bytes, shown ${isOpen(selected) ? "decompressed" : "compressed"}`]);
      if (n.value) rows.push(["Value", n.value]);
      if (n.problem) rows.push(["Problem", n.problem, "bad"]);
    }
    // Then a small data inspector for the byte under the caret.
    if (caret >= 0 && caret < bytes.length) {
      const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
      const left = bytes.length - caret;
      const origin = originOf(caret);
      if (origin.zone !== undefined) {
        const z = nodes[origin.zone];
        rows.push(["Offset", `~0x${origin.off.toString(16)} (${origin.off}) in the decompressed payload`, "sep"]);
        rows.push(["Stored", `${z.compression} at 0x${z.start.toString(16)}–0x${z.end.toString(16)}`]);
      } else {
        rows.push(["Offset", `0x${origin.file.toString(16)} (${origin.file})`, "sep"]);
        const zone = zoneAtByte(caret);
        if (zone >= 0) rows.push(["Stored", `${nodes[zone].compression} compressed`]);
      }
      rows.push(["u8 / i8", `${bytes[caret]} / ${view.getInt8(caret)}`]);
      if (left >= 2) rows.push(["u16 le / be", `${view.getUint16(caret, true)} / ${view.getUint16(caret, false)}`]);
      if (left >= 4) rows.push(["u32 le / be", `${view.getUint32(caret, true)} / ${view.getUint32(caret, false)}`]);
      const v = varintAt(caret);
      if (v) rows.push(["varint", `${v.value} (${v.length} byte${v.length === 1 ? "" : "s"})`]);
      rows.push(["binary", bytes[caret].toString(2).padStart(8, "0")]);
    }
    details.innerHTML = rows.map(([k, v, cls]) => `<div class="drow ${cls || ""}"><span class="k">${k}</span><span class="v">${escapeHtml(v)}</span></div>`).join("");
  }

  function varintAt(pos) {
    let value = 0n;
    let shift = 0n;
    for (let i = pos; i < bytes.length && i < pos + 10; i++) {
      value |= BigInt(bytes[i] & 0x7f) << shift;
      if (!(bytes[i] & 0x80)) return { value, length: i - pos + 1 };
      shift += 7n;
    }
    return undefined;
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  // Column header for the hex grid.
  $("hexHeader").innerHTML = `<span class="off">offset</span><span class="hexcells">${[...Array(COLS).keys()].map((i) => `<span class="b">${i.toString(16).padStart(2, "0")}</span>`).join("")}</span><span class="ascii">ascii</span>`;

  vscode.postMessage({ type: "ready" });
})();
