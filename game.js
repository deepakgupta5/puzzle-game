// Movement rules for the offline player. All coordinates are lattice points.
"use strict";
class VoxelGame {
  constructor(puzzle, span = 2) {
    const entries = Object.entries(puzzle);
    if (entries.length < 2 || entries.length > 8) throw Error("Choose a puzzle with 2 to 8 pieces.");
    if (!Number.isSafeInteger(span) || span < 1) throw Error("Invalid displacement span.");
    const occupied = new Set();
    this.start = new Map();
    for (const [name, cells] of entries) {
      if (!name || !Array.isArray(cells) || !cells.length) throw Error("Empty piece.");
      const unseen = new Set();
      for (const p of cells) {
        if (!Array.isArray(p) || p.length !== 3 || !p.every(Number.isSafeInteger))
          throw Error("Expected integer voxel coordinates.");
        const key = p.join(",");
        if (occupied.has(key)) throw Error("Two voxels occupy the same cell.");
        occupied.add(key);
        unseen.add(key);
      }
      const queue = [cells[0]];
      unseen.delete(cells[0].join(","));
      for (let i = 0; i < queue.length; i++) {
        for (const axis of VoxelGame.axes) {
          const next = queue[i].map((v, k) => v + axis[k]);
          if (unseen.delete(next.join(","))) queue.push(next);
        }
      }
      if (unseen.size) throw Error("Disconnected piece: " + name);
      this.start.set(name, cells.map(p => p.slice()));
    }
    this.span = span;
    this.initial = {bodies: this.start, offsets: new Map(entries.map(([n]) => [n,[0,0,0]]))};
    this.states = [this.initial];
    this.moves = [];
    this.turn = 0;
  }
  get state() { return this.states[this.turn]; }
  seek(turn) {
    if (!Number.isInteger(turn) || turn < 0 || turn > this.moves.length)
      throw Error("Turn outside move history.");
    this.turn = turn;
  }
  witness() { return {moves: this.moves.slice(0, this.turn)}; }
  move(names, axis, distance) {
    const {bodies, offsets} = this.state;
    const group = new Set(names);
    if (!group.size || group.size !== names.length || group.size >= bodies.size ||
        names.some(n => !bodies.has(n))) throw Error("Select a proper subset of the remaining pieces.");
    if (!VoxelGame.axes.some(a => a.every((v,k) => v === axis[k]) && axis.length === 3))
      throw Error("Select a coordinate axis.");
    const exit = distance === "out";
    if (exit && group.size !== 1) throw Error("Remove one piece at a time.");
    if (!exit && (!Number.isSafeInteger(distance) || distance < 1)) throw Error("Invalid slide length.");
    const dim = axis.findIndex(v => v !== 0);
    const columns = new Map();
    const column = p => p.filter((_,k) => k !== dim).join(",");
    for (const [name, cells] of bodies) {
      if (group.has(name)) continue;
      for (const p of cells) {
        const key = column(p);
        if (!columns.has(key)) columns.set(key, []);
        columns.get(key).push([p[dim],name]);
      }
    }
    for (const name of names) {
      for (const p of bodies.get(name)) {
        for (const [coordinate, obstacle] of columns.get(column(p)) || []) {
          const gap = (coordinate - p[dim]) * axis[dim];
          if (gap > 0 && (exit || gap <= distance)) throw Error(name + " is blocked by " + obstacle + ".");
        }
      }
    }
    const nextBodies = new Map(bodies);
    const nextOffsets = new Map(offsets);
    if (exit) {
      nextBodies.delete(names[0]);
      nextOffsets.delete(names[0]);
      for (const n of nextOffsets.keys()) nextOffsets.set(n, [0,0,0]);
    } else {
      const translate = p => p.map((v,k) => v + axis[k] * distance);
      for (const n of names) {
        nextOffsets.set(n, translate(offsets.get(n)));
        nextBodies.set(n, bodies.get(n).map(translate));
      }
      const anchor = nextOffsets.values().next().value;
      for (const offset of nextOffsets.values()) {
        if (offset.some((v,k) => Math.abs(v - anchor[k]) > this.span))
          throw Error("Slide exceeds the displacement span.");
      }
    }
    this.moves.splice(this.turn, Infinity, {pieces: names.slice(), axis: axis.slice(), distance});
    this.states.splice(this.turn + 1, Infinity, {bodies: nextBodies, offsets: nextOffsets});
    this.turn++;
  }
}
VoxelGame.axes = [[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]];
if (typeof module !== "undefined") module.exports = VoxelGame;
