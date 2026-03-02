import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react"

export type UserRole = "supplier" | "admin" | "auditor"

type AuthUser = {
  name: string
  role: UserRole
}

type AuthContextValue = {
  user: AuthUser | null
  login: (payload: AuthUser) => void
  logout: () => void
  switchRole: (role: UserRole) => void
}

const AUTH_KEY = "nexathon-auth"
const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)

  useEffect(() => {
    const stored = localStorage.getItem(AUTH_KEY)
    if (!stored) {
      return
    }

    try {
      const parsed = JSON.parse(stored) as AuthUser
      if (parsed?.name && parsed?.role) {
        setUser(parsed)
      }
    } catch {
      localStorage.removeItem(AUTH_KEY)
    }
  }, [])

  const value = useMemo<AuthContextValue>(() => ({
    user,
    login: (payload) => {
      setUser(payload)
      localStorage.setItem(AUTH_KEY, JSON.stringify(payload))
    },
    logout: () => {
      setUser(null)
      localStorage.removeItem(AUTH_KEY)
    },
    switchRole: (role) => {
      setUser((current) => {
        if (!current) {
          return current
        }
        const next = { ...current, role }
        localStorage.setItem(AUTH_KEY, JSON.stringify(next))
        return next
      })
    },
  }), [user])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider")
  }
  return context
}
