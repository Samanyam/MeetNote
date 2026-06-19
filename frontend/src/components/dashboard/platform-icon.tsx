import { Video } from "lucide-react";
import type { Platform } from "@/types";

const colors: Record<Platform, string> = {
  zoom: "bg-blue-500",
  teams: "bg-purple-600",
  google_meet: "bg-green-600",
  webex: "bg-teal-600",
};
const labels: Record<Platform, string> = {
  zoom: "Zoom", teams: "Teams", google_meet: "Google Meet", webex: "Webex",
};

export function PlatformIcon({ platform }: { platform: Platform }) {
  return (
    <div className={`flex h-9 w-9 items-center justify-center rounded-lg text-white ${colors[platform]}`}>
      <Video className="h-4 w-4" />
    </div>
  );
}
export { labels as platformLabels };
