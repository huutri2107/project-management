import { useAsync } from '../../../shared/hooks/useAsync'
import { listTeams, type Team } from '../api/submissions'

export function useTeams() {
  return useAsync<Team[]>(signal => listTeams(signal), [])
}
