import type { ApiClient } from "./api";

/** The thresholds that turn a forecast into a suggested weather alert (GET and PUT /api/v1/staff/weather/rules). */
export const RULE_METRICS = ["fire_danger", "wind_gust", "rain_24h", "rain_1h"] as const;
export type RuleMetric = (typeof RULE_METRICS)[number];
export const RULE_SEVERITIES = ["high", "medium", "low"] as const;
export type RuleSeverity = (typeof RULE_SEVERITIES)[number];

export interface RuleIn {
  metric: RuleMetric;
  /** fire_danger: the class rank (0 low … 4 extreme); wind_gust: km/h; rain: mm. */
  threshold: number;
  severity: RuleSeverity;
  enabled: boolean;
}

export interface WeatherRule extends RuleIn {
  id: number;
  /** null: a national rule; a code: that gouvernorat's own rule, which overrides the national one there. */
  gouvernorat_code: number | null;
  updated_by: string | null;
  updated_at: string;
}

const R = "/api/v1/staff/weather/rules";

export const rulesKeys = { all: ["weather-rules"] as const };

export function weatherRulesApi(api: ApiClient) {
  return {
    weatherRules: (signal?: AbortSignal) => api.request<WeatherRule[]>(R, { signal }),
    /** Replace the rules of one scope; an empty list returns a gouvernorat to the national rules. */
    setWeatherRules: (body: { gouvernorat_code: number | null; rules: RuleIn[] }) =>
      api.request<WeatherRule[]>(R, { method: "PUT", body }),
  };
}
