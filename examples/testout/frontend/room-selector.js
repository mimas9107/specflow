/* 會議室預約選擇器組件：時段篩選、三欄連動、已預約檢查與查無提示。 */
(function (root) {
  "use strict";

  const Logic = root.RoomLogic;

  function addOption(select, value, label, disabled) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    option.disabled = !!disabled;
    select.appendChild(option);
  }

  function createRoomSelector(options) {
    const container = options.root;
    if (!container) throw new Error("root is required");
    const apiBase = String(options.apiBase || "http://localhost:8000").replace(
      /\/$/,
      ""
    );

    const dom = {
      date: document.createElement("input"),
      slot: document.createElement("select"),
      code: document.createElement("input"),
      building: document.createElement("select"),
      room: document.createElement("select"),
      message: document.createElement("p"),
      capacity: document.createElement("span"),
      refresh: document.createElement("button"),
      retry: document.createElement("button"),
    };

    dom.date.type = "date";
    dom.code.type = "text";
    dom.code.setAttribute("aria-label", "會議室代碼");
    dom.message.setAttribute("role", "status");
    dom.refresh.textContent = "重新整理";
    dom.retry.textContent = "重新載入";
    dom.retry.hidden = true;

    function labeled(label, element) {
      const wrapper = document.createElement("label");
      wrapper.appendChild(document.createTextNode(label + " "));
      wrapper.appendChild(element);
      return wrapper;
    }

    container.appendChild(labeled("預約日期", dom.date));
    container.appendChild(labeled("預約時段", dom.slot));
    container.appendChild(labeled("會議室代碼", dom.code));
    container.appendChild(labeled("大樓", dom.building));
    container.appendChild(labeled("會議室", dom.room));
    container.appendChild(dom.capacity);
    container.appendChild(dom.message);
    container.appendChild(dom.refresh);
    container.appendChild(dom.retry);

    const state = {
      rooms: [],
      slots: [],
      loading: false,
      error: null,
      disabled: false,
      composing: false,
      requestSeq: 0,
      controller: null,
      message: "",
      value: {
        date: options.date || "2026-12-18",
        slot: "",
        roomCode: "",
        building: "",
        roomName: "",
      },
    };

    function controlsDisabled() {
      // 首次載入失敗且無舊清單時停用欄位；已有舊清單時欄位仍可用。
      return (
        state.loading ||
        state.disabled ||
        (!!state.error && state.rooms.length === 0)
      );
    }

    function emitChange() {
      const detail = {
        slot: state.value.slot,
        roomCode: state.value.roomCode,
        building: state.value.building,
        roomName: state.value.roomName,
      };
      container.dispatchEvent(
        new CustomEvent("change", { detail: detail, bubbles: false })
      );
    }

    function isSelectedRoomStillAvailable() {
      if (!state.value.roomCode) return true;
      const result = Logic.resolveCodeSelection(
        state.rooms,
        state.value.roomCode,
        state.value.slot
      );
      if (result.status === "ok") {
        state.value.roomCode = result.roomCode;
        state.value.building = result.building;
        state.value.roomName = result.roomName;
        state.message = "";
        return true;
      }
      state.value.building = "";
      state.value.roomName = "";
      state.message = result.message;
      return false;
    }

    function render() {
      const locked = controlsDisabled();
      dom.date.disabled = locked;
      dom.slot.disabled = locked;
      dom.code.disabled = locked;
      dom.building.disabled = locked;
      dom.room.disabled = locked;
      dom.refresh.disabled = state.disabled;
      dom.retry.hidden = !state.error;
      dom.retry.disabled = false;

      if (dom.date.value !== state.value.date) dom.date.value = state.value.date;

      dom.slot.replaceChildren();
      addOption(dom.slot, "", "請選擇時段", false);
      state.slots.forEach((slot) => addOption(dom.slot, slot, slot, false));
      dom.slot.value = state.value.slot;

      const buildings = [];
      state.rooms.forEach((room) => {
        if (buildings.indexOf(room.building) === -1) buildings.push(room.building);
      });
      dom.building.replaceChildren();
      addOption(dom.building, "", "請選擇大樓", false);
      buildings.forEach((building) =>
        addOption(dom.building, building, building, false)
      );
      dom.building.value = state.value.building;

      dom.room.replaceChildren();
      addOption(dom.room, "", "請選擇會議室", false);
      Logic.getRoomOptions(
        state.rooms,
        state.value.slot,
        state.value.building
      ).forEach((item) =>
        addOption(dom.room, item.roomCode, item.label, item.disabled)
      );
      // 會議室下拉選單反映「已選取的會議室」，而非使用者輸入的代碼。
      // 代碼保留但發生衝突／查無時，大樓與會議室必須清空。
      if (state.value.roomName) dom.room.value = state.value.roomCode;
      else dom.room.value = "";

      if (dom.code.value !== state.value.roomCode) {
        dom.code.value = state.value.roomCode;
      }

      const selected = Logic.findRoomByCode(state.rooms, state.value.roomCode);
      dom.capacity.textContent =
        selected && state.value.roomName
          ? "容納人數：" + selected.capacity + " 人"
          : "";
      dom.message.textContent = state.error ? state.error : state.message;
    }

    async function load(date) {
      const requestSeq = ++state.requestSeq;
      if (state.controller) state.controller.abort();
      const controller = new AbortController();
      state.controller = controller;
      state.value.date = date;
      state.loading = true;
      state.error = null;
      render();

      let timedOut = false;
      const timer = setTimeout(function () {
        timedOut = true;
        controller.abort();
      }, 10000);

      try {
        const response = await fetch(
          apiBase + "/api/rooms?date=" + encodeURIComponent(date),
          { signal: controller.signal }
        );
        if (!response.ok) throw new Error("HTTP " + response.status);
        const data = await response.json();
        if (
          !data ||
          !Array.isArray(data.rooms) ||
          !Array.isArray(data.slots)
        ) {
          throw new Error("invalid payload");
        }
        if (requestSeq !== state.requestSeq) return;
        state.rooms = data.rooms;
        state.slots = data.slots;
        state.value.date = data.date || date;
        isSelectedRoomStillAvailable();
      } catch (error) {
        if (requestSeq !== state.requestSeq) return;
        state.error = Logic.MESSAGES.loadFailed;
        if (!timedOut && error && error.name === "AbortError") return;
      } finally {
        clearTimeout(timer);
        if (requestSeq === state.requestSeq) {
          state.loading = false;
          render();
        }
      }
    }

    function onDateChange() {
      load(dom.date.value);
    }

    function onSlotChange() {
      const slot = dom.slot.value;
      if (slot === state.value.slot) return;
      state.value.slot = slot;
      state.message = "";
      isSelectedRoomStillAvailable();
      render();
      emitChange();
    }

    function onCodeChange() {
      if (state.composing) return;
      const raw = dom.code.value;
      if (Logic.normalizeRoomCode(raw) === state.value.roomCode) return;
      const result = Logic.resolveCodeSelection(
        state.rooms,
        raw,
        state.value.slot
      );
      state.value.roomCode = result.roomCode;
      state.value.building = result.building || "";
      state.value.roomName = result.roomName || "";
      state.message = result.message;
      render();
      emitChange();
    }

    function onBuildingChange() {
      const building = dom.building.value;
      if (building === state.value.building) return;
      state.value.building = building;
      state.value.roomCode = "";
      state.value.roomName = "";
      state.message = "";
      render();
      emitChange();
    }

    function onRoomChange() {
      const roomCode = dom.room.value;
      if (!roomCode || roomCode === state.value.roomCode) return;
      const room = Logic.findRoomByCode(state.rooms, roomCode);
      if (!room) return;
      state.value.roomCode = room.roomCode;
      state.value.building = room.building;
      state.value.roomName = room.roomName;
      state.message = "";
      render();
      emitChange();
    }

    function onCompositionStart() {
      state.composing = true;
    }

    function onCompositionEnd() {
      state.composing = false;
    }

    dom.date.addEventListener("change", onDateChange);
    dom.slot.addEventListener("change", onSlotChange);
    dom.code.addEventListener("change", onCodeChange);
    dom.code.addEventListener("compositionstart", onCompositionStart);
    dom.code.addEventListener("compositionend", onCompositionEnd);
    dom.building.addEventListener("change", onBuildingChange);
    dom.room.addEventListener("change", onRoomChange);
    dom.refresh.addEventListener("click", function () {
      load(state.value.date);
    });
    dom.retry.addEventListener("click", function () {
      load(state.value.date);
    });

    render();

    return {
      load: load,
      getValue: function () {
        return Object.assign({}, state.value);
      },
      setValue: function (value) {
        Object.assign(state.value, value);
        render();
      },
      setRooms: function (payload) {
        state.rooms = payload.rooms || [];
        state.slots = payload.slots || [];
        state.error = null;
        isSelectedRoomStillAvailable();
        render();
      },
      setDisabled: function (value) {
        state.disabled = !!value;
        render();
      },
      getMessage: function () {
        return dom.message.textContent;
      },
      destroy: function () {
        if (state.controller) state.controller.abort();
        container.replaceChildren();
      },
    };
  }

  root.RoomSelector = { createRoomSelector: createRoomSelector };
})(typeof globalThis !== "undefined" ? globalThis : this);
