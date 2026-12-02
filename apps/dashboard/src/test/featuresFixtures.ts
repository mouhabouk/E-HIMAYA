import { vi } from "vitest";
import type { Audience, FeatureRule, featuresApi } from "../lib/features";
import { AUDIENCES, FEATURE_RULES, FEATURES, IDEAS, NO_FEATURES, PREVIEW, SEES, WHO_ROWS } from "./featuresData";

const [FIRST] = FEATURE_RULES as [FeatureRule, ...FeatureRule[]];
const [GROUP] = AUDIENCES as [Audience, ...Audience[]];

export function fakeFeaturesApi(): ReturnType<typeof featuresApi> {
  return {
    myFeatures: vi.fn(() => Promise.resolve(NO_FEATURES)),
    featureCatalogue: vi.fn(() => Promise.resolve(FEATURES)),
    featureRules: vi.fn(() => Promise.resolve(FEATURE_RULES)),
    createFeatureRule: vi.fn(() => Promise.resolve(FIRST)),
    revokeFeatureRule: vi.fn(() => Promise.resolve({ ...FIRST, state: "revoked" as const })),
    featurePreview: vi.fn(() => Promise.resolve(PREVIEW)),
    featureIdeas: vi.fn(() => Promise.resolve(IDEAS)),
    featureSystems: vi.fn(() => Promise.resolve([])),
    grantFeatureSystem: vi.fn(() => Promise.resolve({ id: "a1", features: [], skipped: [] })),
    featureAudiences: vi.fn(() => Promise.resolve(AUDIENCES)),
    createAudience: vi.fn(() => Promise.resolve(GROUP)),
    updateAudience: vi.fn(() => Promise.resolve(GROUP)),
    featureExplain: vi.fn((key: string) => Promise.resolve({ key, rows: WHO_ROWS })),
    featureSees: vi.fn(() => Promise.resolve(SEES)),
  };
}
