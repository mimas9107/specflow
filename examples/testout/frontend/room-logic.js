/* 會議室選擇器的純邏輯函式：無 DOM、無 API 依存，可供瀏覽器與 node --test 共用。 */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  } else {
    root.RoomLogic = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const MESSAGES = {
    notFound: "查無此會議室代碼，請確認後再輸入。",
    conflict: "該會議室於此時段已被預約，請改選其他會議室或時段。",
    loadFailed: "會議室清單暫時無法取得，請稍後再試。",
  };

  function normalizeRoomCode(input) {
    return String(input == null ? "" : input).trim().toUpperCase();
  }

  function findRoomByCode(rooms, code) {
    const target = normalizeRoomCode(code);
    if (!target) return null;
    return (
      (rooms || []).find(
        (room) => normalizeRoomCode(room.roomCode) === target
      ) || null
    );
  }

  function isSlotBooked(room, slot) {
    if (!room || !slot) return false;
    return (room.bookedSlots || []).includes(slot);
  }

  function filterByBuilding(rooms, building) {
    if (!building) return [];
    return (rooms || []).filter((room) => room.building === building);
  }

  function getRoomOptions(rooms, slot, building) {
    const source = building
      ? filterByBuilding(rooms, building)
      : rooms || [];
    return source.map((room) => {
      const booked = isSlotBooked(room, slot);
      return {
        roomCode: room.roomCode,
        building: room.building,
        roomName: room.roomName,
        capacity: room.capacity,
        booked: booked,
        disabled: booked,
        label: booked ? room.roomName + "（已預約）" : room.roomName,
      };
    });
  }

  function resolveCodeSelection(rooms, code, slot) {
    const roomCode = normalizeRoomCode(code);
    const room = findRoomByCode(rooms, roomCode);
    if (!room) {
      return {
        status: "not-found",
        roomCode: roomCode,
        building: "",
        roomName: "",
        message: MESSAGES.notFound,
      };
    }
    if (isSlotBooked(room, slot)) {
      return {
        status: "conflict",
        roomCode: roomCode,
        building: "",
        roomName: "",
        message: MESSAGES.conflict,
      };
    }
    return {
      status: "ok",
      roomCode: room.roomCode,
      building: room.building,
      roomName: room.roomName,
      capacity: room.capacity,
      message: "",
    };
  }

  return {
    MESSAGES: MESSAGES,
    normalizeRoomCode: normalizeRoomCode,
    findRoomByCode: findRoomByCode,
    isSlotBooked: isSlotBooked,
    filterByBuilding: filterByBuilding,
    getRoomOptions: getRoomOptions,
    resolveCodeSelection: resolveCodeSelection,
  };
});
