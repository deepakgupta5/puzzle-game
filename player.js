"use strict";
const byId = id => document.getElementById(id);
const palette = ["#cf604b","#3b8291","#d6a64a","#766caa","#659462","#a76483","#4878ae","#9e7948"];
let game;
function selection() {
  return Array.from(byId("pieces").querySelectorAll("input:checked"), input => input.value);
}
function redraw() {
  const entries = Array.from(game.start.keys(), name => [name,game.state.bodies.get(name) || []]);
  const poses = new Map(Array.from(game.state.bodies.keys(), n => [n,[0,0,0]]));
  drawPuzzle(document.querySelector("canvas"), entries, poses, palette, Number(byId("rotation").value));
}
function refresh() {
  const selected = new Set(selection());
  const container = byId("pieces");
  container.replaceChildren();
  let index = 0;
  for (const name of game.start.keys()) {
    const color = palette[index++];
    if (!game.state.bodies.has(name)) continue;
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.value = name;
    input.checked = selected.has(name);
    label.style.borderBottom = "4px solid " + color;
    label.append(input, document.createTextNode(name));
    container.append(label);
  }
  const finished = game.state.bodies.size === 1;
  byId("slide").disabled = byId("exit").disabled = finished;
  byId("undo").disabled = !game.turn;
  byId("redo").disabled = game.turn === game.moves.length;
  byId("status").textContent = (finished ? "Disassembled" : game.state.bodies.size + " pieces remaining") + " | Moves: " + game.turn;
  redraw();
}
function play(distance) {
  try {
    game.move(selection(), VoxelGame.axes[byId("axis").selectedIndex], distance);
    refresh();
  } catch (err) { byId("status").textContent = err.message; }
}
byId("slide").onclick = () => play(byId("length").valueAsNumber);
byId("exit").onclick = () => play("out");
byId("undo").onclick = () => {game.seek(game.turn - 1); refresh();};
byId("redo").onclick = () => {game.seek(game.turn + 1); refresh();};
byId("rotation").oninput = redraw;
byId("load").onchange = async event => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    game = new VoxelGame(JSON.parse(await file.text()));
    byId("pieces").replaceChildren();
    refresh();
  } catch (err) { byId("status").textContent = err.message; }
};
byId("save").onclick = () => {
  const link = document.createElement("a");
  const blob = new Blob([JSON.stringify(game.witness(), null, 2)], {type:"application/json"});
  link.href = URL.createObjectURL(blob);
  link.download = "moves.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
game = new VoxelGame({"A": [[2, 0, 2], [2, 0, 3], [2, 1, 2], [2, 2, 2], [2, 2, 3], [2, 3, 1], [2, 3, 2], [3, 0, 2], [3, 0, 3], [3, 1, 2]], "B": [[1, 2, 1], [1, 2, 2], [1, 2, 3], [2, 0, 0], [2, 1, 0], [2, 2, 1], [2, 3, 0], [3, 0, 0], [3, 0, 1], [3, 1, 0], [3, 1, 1], [3, 2, 0], [3, 2, 1], [3, 3, 0], [3, 3, 1]], "C": [[0, 0, 0], [0, 0, 1], [0, 0, 2], [0, 0, 3], [0, 1, 0], [0, 1, 1], [0, 1, 2], [0, 1, 3], [0, 2, 0], [0, 2, 1], [0, 2, 3], [1, 0, 0], [1, 0, 1], [1, 0, 2], [1, 0, 3], [1, 1, 0], [1, 1, 1], [1, 1, 2], [1, 1, 3], [1, 2, 0], [1, 3, 0], [2, 0, 1], [2, 1, 1], [2, 2, 0]], "D": [[0, 2, 2], [0, 3, 0], [0, 3, 1], [0, 3, 2], [0, 3, 3], [1, 3, 1], [1, 3, 2], [1, 3, 3], [2, 1, 3], [2, 3, 3], [3, 1, 3], [3, 2, 2], [3, 2, 3], [3, 3, 2], [3, 3, 3]]});
refresh();
