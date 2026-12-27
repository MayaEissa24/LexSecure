import { request } from './client'

export type User = { id: number; email: string; full_name: string }

export function register(email: string, fullName: string, password: string): Promise<User> {
  return request('/api/auth/register', {
    method: 'POST',
    json: { email, full_name: fullName, password },
  })
}

export async function login(email: string, password: string): Promise<string> {
  const answer = await request<{ access_token: string }>('/api/auth/login', {
    method: 'POST',
    form: { username: email, password },
  })
  return answer.access_token
}

export function getMe(): Promise<User> {
  return request('/api/auth/me')
}
