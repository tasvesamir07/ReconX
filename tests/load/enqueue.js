import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  vus: 5,
  duration: "20s",
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<800"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000/api/v1";
const SESSION_COOKIE = __ENV.SESSION_COOKIE || "";
const ASSET_ID = __ENV.ASSET_ID || "";

export default function () {
  if (!SESSION_COOKIE || !ASSET_ID) {
    sleep(1);
    return;
  }

  const res = http.post(
    `${BASE_URL}/scans`,
    JSON.stringify({
      approved_asset_id: ASSET_ID,
      target_url: "https://example.com",
      preset: "normal",
    }),
    {
      headers: {
        "Content-Type": "application/json",
        Cookie: `reconx_session=${SESSION_COOKIE}`,
      },
    }
  );
  check(res, {
    "scan enqueued 201": (r) => r.status === 201,
  });
  sleep(1);
}
