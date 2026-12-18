export type CaseStatus = "passed" | "failed" | "not-run";

export type StatusFilter = "all" | CaseStatus;

export interface Run {
  id: string;
  name: string;
  version: string;
  createdAt: string;
}

export interface Summary {
  runId: string;
  total: number;
  passed: number;
  failed: number;
  notRun: number;
  passRate: number;
}

export interface CaseItem {
  id: string;
  title: string;
  status: CaseStatus;
  failureReason: string | null;
  checkedAt: string;
}

export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
  };
}
