export type RunStatus =
  | "queued"
  | "running"
  | "awaiting_plan_approval"
  | "awaiting_final_approval"
  | "completed"
  | "failed"
  | "rejected";

export type TaskStatus = "pending" | "in_progress" | "done";

export interface Task {
  id: string;
  title: string;
  description: string;
  depends_on: string[];
  files: string[];
  status: TaskStatus;
}

export interface Plan {
  summary: string;
  tasks: Task[];
}

export interface Component {
  name: string;
  responsibility: string;
  files: string[];
}

export interface Architecture {
  overview: string;
  components: Component[];
  file_layout: string[];
  data_model: string;
  decisions: string[];
}

export interface Issue {
  file: string;
  severity: "blocker" | "major" | "minor";
  description: string;
  suggestion: string;
}

export interface Review {
  approved: boolean;
  score: number;
  summary: string;
  issues: Issue[];
}

export interface TestRun {
  passed: boolean;
  exit_code: number;
  passed_count: number;
  failed_count: number;
  output: string;
  duration_ms: number;
  sandbox: string;
  timed_out: boolean;
}

export interface RunState {
  requirement: string;
  phase: "plan" | "build";
  plan: Plan | null;
  architecture: Architecture | null;
  files: Record<string, string>;
  reviews: Review[];
  test_runs: TestRun[];
  review_rounds: number;
  test_fixes: number;
}

export interface RunSummary {
  id: number;
  title: string;
  status: RunStatus;
  phase: string;
  created_at: string;
  updated_at: string;
}

export interface Run extends RunSummary {
  requirement: string;
  error: string | null;
  state: RunState;
  published_url: string | null;
  tasks_total: number;
  tasks_done: number;
}

export interface RunEvent {
  id: number;
  at: string;
  agent: string;
  kind: string;
  message: string;
  data: Record<string, unknown> | null;
}

export interface AppConfig {
  sandbox: string;
  publish_enabled: boolean;
  max_review_rounds: number;
  max_test_fixes: number;
  auth_required: boolean;
}
