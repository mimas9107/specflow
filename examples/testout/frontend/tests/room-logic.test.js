/* 前端純邏輯單元測試：node --test tests/room-logic.test.js */
"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const Logic = require("../room-logic.js");

const ROOMS = [
  {
    roomCode: "A301",
    building: "A 棟",
    roomName: "玉山廳",
    capacity: 12,
    bookedSlots: ["09:00-10:00", "14:00-15:00"],
  },
  {
    roomCode: "A302",
    building: "A 棟",
    roomName: "阿里山廳",
    capacity: 6,
    bookedSlots: [],
  },
  {
    roomCode: "B201",
    building: "B 棟",
    roomName: "合歡廳",
    capacity: 8,
    bookedSlots: ["10:00-11:00"],
  },
];

const SLOT = "09:00-10:00";

test("T01 輸入小寫含空白之可用會議室代碼", () => {
  const result = Logic.resolveCodeSelection(ROOMS, " a302 ", SLOT);
  assert.equal(result.status, "ok");
  assert.equal(result.roomCode, "A302");
  assert.equal(result.building, "A 棟");
  assert.equal(result.roomName, "阿里山廳");
  assert.equal(result.capacity, 6);
  assert.equal(result.message, "");
});

test("T02 輸入該時段已被預約之會議室代碼", () => {
  const result = Logic.resolveCodeSelection(ROOMS, "A301", SLOT);
  assert.equal(result.status, "conflict");
  assert.equal(result.roomCode, "A301");
  assert.equal(result.building, "");
  assert.equal(result.roomName, "");
  assert.equal(result.message, Logic.MESSAGES.conflict);
});

test("T03 下拉選單反灰標註已預約會議室", () => {
  const options = Logic.getRoomOptions(ROOMS, SLOT, "A 棟");
  assert.equal(options.length, 2);
  assert.equal(options[0].roomCode, "A301");
  assert.equal(options[0].disabled, true);
  assert.equal(options[0].label, "玉山廳（已預約）");
  assert.equal(options[1].roomCode, "A302");
  assert.equal(options[1].disabled, false);
  assert.equal(options[1].label, "阿里山廳");
});

test("T04 切換大樓清空舊選取並只列該大樓會議室", () => {
  const rooms = Logic.filterByBuilding(ROOMS, "B 棟");
  assert.deepEqual(
    rooms.map((room) => room.roomCode),
    ["B201"]
  );
  const options = Logic.getRoomOptions(ROOMS, SLOT, "B 棟");
  assert.deepEqual(
    options.map((item) => item.roomCode),
    ["B201"]
  );
});

test("T05 輸入查無會議室代碼", () => {
  const result = Logic.resolveCodeSelection(ROOMS, "Z999", SLOT);
  assert.equal(result.status, "not-found");
  assert.equal(result.roomCode, "Z999");
  assert.equal(result.building, "");
  assert.equal(result.roomName, "");
  assert.equal(result.message, Logic.MESSAGES.notFound);
});

test("正規化不依賴 maxlength：含前後空白仍保留完整代碼", () => {
  assert.equal(Logic.normalizeRoomCode("  a301\n"), "A301");
  assert.equal(Logic.normalizeRoomCode(null), "");
  assert.equal(Logic.findRoomByCode(ROOMS, "b201").roomName, "合歡廳");
});

test("時段判定使用精確比對", () => {
  assert.equal(Logic.isSlotBooked(ROOMS[0], SLOT), true);
  assert.equal(Logic.isSlotBooked(ROOMS[1], SLOT), false);
  assert.equal(Logic.isSlotBooked(ROOMS[2], SLOT), false);
  assert.equal(Logic.isSlotBooked(ROOMS[2], "10:00-11:00"), true);
});
