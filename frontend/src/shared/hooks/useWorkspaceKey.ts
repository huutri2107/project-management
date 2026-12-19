import { createContext, useContext } from 'react'

export const WorkspacePrefix = createContext('')

export function useWorkspaceKey(key: string) {
  return useContext(WorkspacePrefix) + key
}
