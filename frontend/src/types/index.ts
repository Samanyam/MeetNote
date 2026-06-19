export type MeetingStatus =
  | "scheduled" | "joining" | "active" | "processing" | "completed" | "failed";

export type Platform = "zoom" | "teams" | "google_meet" | "webex";

export interface Meeting {
  id: string;
  title: string;
  platform: Platform;
  meeting_url: string;
  status: MeetingStatus;
  scheduled_at: string | null;
  started_at: string | null;
  ended_at: string | null;
  participants: string[];
  created_at: string;
}

export interface TranscriptEntry {
  speaker_id: string;
  speaker_name: string | null;
  text: string;
  start_time: number;
  end_time: number;
  confidence?: number;
}

export interface ActionItem {
  task: string;
  owner: string;
  deadline: string;
  priority: "high" | "medium" | "low";
}

export interface DiscussionPoint {
  topic: string;
  details: string;
}

export interface MoM {
  id: string;
  meeting_id: string;
  title: string;
  date: string;
  participants: string[];
  agenda: string[];
  key_discussion_points: DiscussionPoint[];
  decisions_made: string[];
  action_items: ActionItem[];
  summary: string;
  pdf_url?: string;
  docx_url?: string;
}
