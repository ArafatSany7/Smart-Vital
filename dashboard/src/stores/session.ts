import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { api, ApiError } from "@/lib/api/client";
import type { ApiSignIn } from "@/lib/api/types";
import { authenticate, type AuthResult } from "@/lib/auth/mock-auth";
import { USES_API } from "@/lib/mode";
import type { Clinician } from "@/lib/vitals/types";

interface SessionState {
  clinician: Clinician | null;
  hydrated: boolean;
  signIn: (email: string, passcode: string) => Promise<AuthResult>;
  signOut: () => Promise<void>;
  expire: () => void;
}

async function signInWithApi(email: string, passcode: string): Promise<AuthResult> {
  try {
    const { clinician } = await api<ApiSignIn>("auth/login", {
      method: "POST",
      body: { email: email.trim(), password: passcode },
    });
    return { ok: true, clinician };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return { ok: false, error: "That email or passcode is not right." };
    }
    return { ok: false, error: error instanceof Error ? error.message : "Sign-in failed." };
  }
}

export const useSession = create<SessionState>()(
  persist(
    (set) => ({
      clinician: null,
      hydrated: false,
      signIn: async (email, passcode) => {
        const result = USES_API ? await signInWithApi(email, passcode) : authenticate(email, passcode);
        if (result.ok) set({ clinician: result.clinician });
        return result;
      },
      signOut: async () => {
        set({ clinician: null });
        if (USES_API) await api("auth/logout", { method: "POST" }).catch(() => undefined);
      },
      expire: () => set({ clinician: null }),
    }),
    {
      name: "smart-vitals-session",
      version: 1,
      storage: createJSONStorage(() => sessionStorage),
      partialize: (state) => ({ clinician: state.clinician }),
      migrate: () => ({ clinician: null }),
      skipHydration: true,
    },
  ),
);
