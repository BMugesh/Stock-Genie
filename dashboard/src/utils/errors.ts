/**
 * API Error Utilities
 *
 * Provides consistent error parsing so every component shows the same
 * quality of error message regardless of where the failure originated.
 */

/** Extract a human-readable message from any thrown value. */
export function parseApiError(err: unknown): string {
  if (err instanceof Error) return err.message;
  if (typeof err === "string") return err;
  return "An unexpected error occurred. Please try again.";
}

/** Standard error categories used as keys in the Zustand errors map. */
export const ErrorKeys = {
  HISTORICAL: "historical",
  PREDICTIONS: "predictions",
  TRAINING: "training",
  SYMBOLS: "symbols",
  METRICS: "metrics",
} as const;

export type ErrorKey = (typeof ErrorKeys)[keyof typeof ErrorKeys];
