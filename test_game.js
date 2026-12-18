const test = require("node:test");
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const Game = require("./game");
const x = [1,0,0];
const board = {A:[[0,0,0]], B:[[2,0,0]], C:[[0,2,0]]};

test("a slide cannot jump through an obstruction", () => {
  const game = new Game(board);
  assert.throws(() => game.move(["A"], x, 3), /blocked by B/);
  assert.throws(() => game.move(["A"], x, "out"), /blocked by B/);
  assert.equal(game.turn, 0);
});
test("moves after undo replace redo only on success", () => {
  const game = new Game(board);
  game.move(["A","B"], x, 1);
  game.seek(0);
  assert.throws(() => game.move(["A","B"], x, "out"));
  assert.equal(game.moves.length, 1);
  game.seek(1);
  assert.deepEqual(game.state.bodies.get("A"), [[1,0,0]]);
  game.seek(0);
  game.move(["B"], x, "out");
  assert.equal(game.moves.length, 1);
  assert.deepEqual(game.witness().moves[0].pieces, ["B"]);
});
test("relative offsets are bounded and reset after extraction", () => {
  const game = new Game(board,1);
  game.move(["C"], x, 1);
  assert.throws(() => game.move(["C"], x, 1), /span/);
  game.move(["B"], x, "out");
  game.move(["C"], x, 1);
  assert.deepEqual(game.state.bodies.get("C"), [[2,2,0]]);
});
test("invalid geometry and moves rejected", () => {
  assert.throws(() => new Game({A:[[0,0,0],[2,0,0]], B:[[3,0,0]]}), /Disconnected/);
  assert.throws(() => new Game({A:[[0,0,0]], B:[[0,0,0]]}), /same cell/);
  const game = new Game(board);
  for (const group of [[], ["A","A"], ["X"], ["A","B","C"]])
    assert.throws(() => game.move(group,x,1));
  assert.throws(() => game.move(["A"], [1,1,0], 1));
});
test("full solver witness plays, rewinds and replays independently in Python", () => {
  const game = new Game(require("./examples/interlock.json"));
  const python = (args, input) => execFileSync("python3", args, {cwd:__dirname, input, encoding:"utf8"});
  const solution = JSON.parse(python(["-m","puzzle","disassemble","examples/interlock.json","--span","2"]));
  for (const move of solution.moves) game.move(move.pieces, move.axis, move.distance);
  assert.equal(game.state.bodies.size, 1);
  assert.deepEqual(game.witness().moves, solution.moves);
  game.seek(0);
  assert.equal(game.state.bodies.size, 4);
  game.seek(solution.moves.length);
  const checked = python(["-c", "import json,sys; from puzzle.geometry import Shape; from puzzle.replay import replay; print(len(replay(Shape.parse(json.load(open('examples/interlock.json'))),json.load(sys.stdin)['moves'],2)))"], JSON.stringify(game.witness()));
  assert.equal(checked.trim(), "3");
});
