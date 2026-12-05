import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from 'react'
import * as authService from './authService'
import { AuthContext } from './authState'

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [accessToken, setAccessToken] = useState(null)
  const [expiresIn, setExpiresIn] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [authError, setAuthError] = useState('')

  useEffect(() => {
    let active = true
    authService.refresh()
      .then((result) => {
        if (active) {
          setUser(result.user)
          setAccessToken(result.access_token)
          setExpiresIn(result.expires_in)
        }
      })
      .catch((error) => {
        if (active && error.status !== 401) {
          setAuthError(error.message)
        }
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!accessToken || !expiresIn) return undefined

    let active = true
    let timer
    const renew = async () => {
      try {
        const result = await authService.refresh()
        if (active) {
          setUser(result.user)
          setAccessToken(result.access_token)
          setExpiresIn(result.expires_in)
          setAuthError('')
        }
      } catch (error) {
        if (!active) return
        if (error.status === 401) {
          setUser(null)
          setAccessToken(null)
          setExpiresIn(0)
        } else {
          setAuthError(error.message)
          timer = window.setTimeout(renew, 30000)
        }
      }
    }

    timer = window.setTimeout(
      renew,
      Math.max(30, expiresIn - 60) * 1000,
    )
    return () => {
      active = false
      window.clearTimeout(timer)
    }
  }, [accessToken, expiresIn])

  const login = useCallback(async (email, password) => {
    const result = await authService.login(email, password)
    setUser(result.user)
    setAccessToken(result.access_token)
    setExpiresIn(result.expires_in)
    setAuthError('')
    return result.user
  }, [])

  const register = useCallback((email, password) => {
    return authService.register(email, password)
  }, [])

  const logout = useCallback(async () => {
    setUser(null)
    setAccessToken(null)
    setExpiresIn(0)
    try {
      await authService.logout()
      setAuthError('')
    } catch (error) {
      setAuthError(error.message)
    }
  }, [])

  const refreshProfile = useCallback(async () => {
    if (!accessToken) return null
    const profile = await authService.getCurrentUser(accessToken)
    setUser(profile)
    return profile
  }, [accessToken])

  const value = useMemo(() => ({
    user,
    accessToken,
    expiresIn,
    isLoading,
    authError,
    login,
    register,
    logout,
    refreshProfile,
  }), [
    user,
    accessToken,
    expiresIn,
    isLoading,
    authError,
    login,
    register,
    logout,
    refreshProfile,
  ])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
