import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Lock, Mail } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { getApiErrorMessage } from '../api/client'
import { ErrorBanner } from '../components/UI'

export default function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(email, password)
      navigate('/dashboard')
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to sign in. Verify your credentials.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen flex-col justify-center bg-ivory-50 px-4 py-12 sm:px-6 lg:px-8">
      <main className="mx-auto w-full max-w-md">
        <div className="mb-8 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-lg bg-sage-600 text-lg font-bold text-white">
            S
          </div>
          <h1 className="mt-4 text-2xl font-semibold tracking-tight text-slateink-900">
            StaySense AI
          </h1>
          <p className="mt-1.5 text-sm text-slateink-500">
            Hotel Booking Intelligence &amp; Operations Platform
          </p>
        </div>

        <div className="rounded-xl border border-ivory-200 bg-white p-6 shadow-sm sm:p-8">
          <h2 className="text-base font-semibold text-slateink-900">Sign in to your workspace</h2>
          <p className="mt-1 text-xs text-slateink-500">
            Access is governed by your assigned hospitality role and property permissions.
          </p>

          <div className="mt-5">
            <ErrorBanner error={error} />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-xs font-medium text-slateink-700">
                Work Email
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slateink-400" aria-hidden="true" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@hotel-group.com"
                  className="w-full rounded-md border border-ivory-300 bg-white py-2 pl-9 pr-3 text-sm text-slateink-900 placeholder:text-slateink-400 focus:border-sage-600 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="block text-xs font-medium text-slateink-700">
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slateink-400" aria-hidden="true" />
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-md border border-ivory-300 bg-white py-2 pl-9 pr-3 text-sm text-slateink-900 placeholder:text-slateink-400 focus:border-sage-600 focus:outline-none"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-md bg-sage-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-sage-700 disabled:opacity-60"
            >
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        </div>
      </main>
    </div>
  )
}
