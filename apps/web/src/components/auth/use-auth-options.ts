"use client";

import { authOptionsSchema } from "@nexus/shared-types";
import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "@/lib/api/client";

/** Public server capabilities (registration, email delivery). */
export function useAuthOptions() {
  return useQuery({
    queryKey: ["auth", "options"],
    queryFn: ({ signal }) =>
      apiRequest("/auth/options", { schema: authOptionsSchema, signal, skipAuthRefresh: true }),
    staleTime: 5 * 60_000,
  });
}
