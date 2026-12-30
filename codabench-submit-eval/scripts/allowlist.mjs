// Exact browser destinations. Never normalize an untrusted URL into a match.
export const urls = Object.freeze({
  home: 'https://www.codabench.org/',
  login: 'https://www.codabench.org/accounts/login/',
  logout: 'https://www.codabench.org/accounts/logout/',
  profile: 'https://www.codabench.org/profile/',
  DanceTrack: 'https://www.codabench.org/competitions/14885/#/participate-tab',
  SportsMOT: 'https://www.codabench.org/competitions/13077/#/participate-tab',
  MOT17: 'https://www.codabench.org/competitions/10049/#/participate-tab',
  MOT20: 'https://www.codabench.org/competitions/10050/#/participate-tab',
})

export function check(url, purpose) {
  if (typeof purpose !== 'string' || !Object.hasOwn(urls, purpose) ||
      purpose === 'home' || typeof url !== 'string' || url !== urls[purpose]) {
    throw new Error('白名单拒绝，停止操作')
  }
  return url
}

// Only call immediately after the corresponding form submission.
export function afterAuth(url, action) {
  if (action !== 'login' && action !== 'logout') throw new Error('非登录或退出操作')
  if (url === urls.home) return 'redirect-only'
  check(url, 'login')
  return 'login'
}
