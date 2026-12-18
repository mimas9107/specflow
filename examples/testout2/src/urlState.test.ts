import { beforeEach, describe, expect, it } from "vitest";
import { buildUrlSearch, parseUrlState, writeUrlState } from "./urlState";

beforeEach(() => {
  window.history.replaceState(null, "", "/");
});

describe("urlState", () => {
  it("解析 runId / status / q 參數", () => {
    expect(parseUrlState("?runId=run-1&status=failed&q=abc")).toEqual({
      runId: "run-1",
      statusFilter: "failed",
      keywordQuery: "abc",
    });
  });

  it("缺少或不合法的參數給預設值", () => {
    expect(parseUrlState("")).toEqual({ runId: null, statusFilter: "all", keywordQuery: "" });
    expect(parseUrlState("?runId=%20&status=unknown")).toEqual({
      runId: null,
      statusFilter: "all",
      keywordQuery: "",
    });
  });

  it("序列化時省略預設值", () => {
    expect(buildUrlSearch({ runId: null, statusFilter: "all", keywordQuery: "" })).toBe("");
    expect(buildUrlSearch({ runId: "run-1", statusFilter: "all", keywordQuery: "" })).toBe("?runId=run-1");
    expect(buildUrlSearch({ runId: "run-1", statusFilter: "failed", keywordQuery: "註冊" })).toBe(
      "?runId=run-1&status=failed&q=%E8%A8%BB%E5%86%8A",
    );
  });

  it("writeUrlState 以 History API 同步到網址列", () => {
    writeUrlState({ runId: "run-2", statusFilter: "passed", keywordQuery: "tc" }, "replace");
    expect(window.location.search).toBe("?runId=run-2&status=passed&q=tc");
    expect(parseUrlState(window.location.search)).toEqual({
      runId: "run-2",
      statusFilter: "passed",
      keywordQuery: "tc",
    });
  });
});
