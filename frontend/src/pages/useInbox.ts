import { useCallback, useEffect, useRef, useState } from 'react'
import { getInbox, type InboxMessage } from '../api/messages'
import { explainError } from '../auth/formErrors'
import { INBOX_CHECK_SECONDS } from '../config'

/** The inbox list. It checks for new messages while the page is open. */
export function useInbox() {
  const [messages, setMessages] = useState<InboxMessage[] | null>(null) // null: not loaded yet
  const [error, setError] = useState<string | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const loading = useRef(false)
  const showError = useRef(true) // the first load and the Refresh button show errors

  const load = useCallback(async () => {
    if (loading.current) return // never two checks at the same time
    loading.current = true
    try {
      setMessages(await getInbox())
      setError(null)
      showError.current = false
    } catch (problem) {
      // An automatic check that fails keeps the old list and says nothing.
      if (showError.current) setError(explainError(problem).form ?? null)
    } finally {
      loading.current = false
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    void load()
    const timer = setInterval(load, INBOX_CHECK_SECONDS * 1000)
    return () => clearInterval(timer)
  }, [load])

  function refresh() {
    showError.current = true
    setRefreshing(true)
    void load()
  }

  return { messages, error, refreshing, refresh }
}
