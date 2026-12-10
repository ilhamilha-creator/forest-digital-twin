import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { AuthUser } from "./api";

interface AuthState {
  user: AuthUser | null;
  setUser: (user: AuthUser | null) => void;
  hasRole: (...roles: string[]) => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      setUser: (user) => set({ user }),
      hasRole: (...roles) => {
        const user = get().user;
        if (!user) return false;
        if (user.roles.includes("admin")) return true;
        return user.roles.some((r) => roles.includes(r));
      },
    }),
    { name: "fdw-auth" },
  ),
);
