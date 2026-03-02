import { useState } from "react"
import { Navigate, useNavigate } from "react-router-dom"
import { ShieldCheckIcon, WalletIcon } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { useAuth, type UserRole } from "@/providers/auth-provider"

export function LoginPage() {
  const navigate = useNavigate()
  const { user, login } = useAuth()
  const [name, setName] = useState("")
  const [role, setRole] = useState<UserRole>("supplier")

  if (user) {
    return <Navigate to="/dashboard" replace />
  }

  return (
    <main className="grid min-h-screen place-items-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheckIcon className="text-primary" />
            Risk Monitor
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="space-y-1">
            <Label htmlFor="name">Name</Label>
            <Input id="name" value={name} onChange={(event) => setName(event.target.value)} placeholder="Operator" />
          </div>

          <div className="space-y-1">
            <Label>Role</Label>
            <Select value={role} onValueChange={(next) => setRole(next as UserRole)}>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="supplier">Supplier</SelectItem>
                <SelectItem value="admin">Admin</SelectItem>
                <SelectItem value="auditor">Auditor</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
        <CardFooter>
          <Button
            className="w-full"
            onClick={() => {
              login({
                name: name.trim() || "Operator",
                role,
              })
              navigate("/dashboard")
            }}
          >
            <WalletIcon data-icon="inline-start" />
            Continue
          </Button>
        </CardFooter>
      </Card>
    </main>
  )
}
