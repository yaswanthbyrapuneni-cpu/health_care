export const ROLES = {
  CHW: { label: 'Community Health Worker', color: 'sky', access: ['assess', 'records', 'facilities'] },
  DOCTOR: { label: 'Medical Officer', color: 'purple', access: ['assess', 'records', 'facilities', 'analytics', 'population'] },
  ADMIN: { label: 'Health Administrator', color: 'amber', access: ['records', 'facilities', 'analytics', 'population', 'compliance'] },
}
