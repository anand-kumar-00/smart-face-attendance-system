import { test, expect } from '@playwright/test'

const viewports = [
  { name: 'mobile-320', width: 320, height: 568 },
  { name: 'mobile-375', width: 375, height: 812 },
  { name: 'mobile-390', width: 390, height: 844 },
  { name: 'mobile-430', width: 430, height: 932 },
  { name: 'tablet-768', width: 768, height: 1024 },
  { name: 'tablet-1024', width: 1024, height: 768 },
  { name: 'desktop-1280', width: 1280, height: 720 },
  { name: 'desktop-1440', width: 1440, height: 900 },
  { name: 'desktop-1920', width: 1920, height: 1080 },
]

let auth
let authCookies

test.beforeAll(async ({ playwright }) => {
  const request = await playwright.request.newContext()
  try {
    const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`
    auth = {
      email: `browsercheck${suffix}@example.org`,
      password: 'Secure-Browser-123!',
    }
    const csrfResponse = await request.get('http://127.0.0.1:8000/api/auth/csrf')
    expect(csrfResponse.ok()).toBeTruthy()
    const { csrf_token } = await csrfResponse.json()
    const response = await request.post('http://127.0.0.1:8000/api/auth/register', {
      headers: { 'X-CSRF-Token': csrf_token },
      data: {
        name: 'Browser Check',
        email: auth.email,
        password: auth.password,
      },
    })
    expect(response.status(), `Test account registration failed: ${await response.text()}`).toBe(201)
    authCookies = (await request.storageState()).cookies
  } finally {
    await request.dispose()
  }
})

test.beforeEach(async ({ page }, testInfo) => {
  const shouldStartSignedOut = [
    'login page renders and protected routes redirect',
    'cookie authentication survives refresh without browser storage tokens',
    'signup form creates and signs in a staff account',
  ].includes(testInfo.title)
  if (!shouldStartSignedOut) await page.context().addCookies(authCookies)
})

async function openWithSignedInSession(page, legacy = null) {
  if (legacy) {
    await page.addInitScript(({ legacyRecords }) => {
      window.localStorage.setItem('attendanceStudents', JSON.stringify(legacyRecords.students))
      window.localStorage.setItem('attendanceClasses', JSON.stringify(legacyRecords.classes))
      window.localStorage.setItem('attendanceSessions', JSON.stringify(legacyRecords.sessions))
    }, { legacyRecords: legacy })
  }
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
}

test('login page renders and protected routes redirect', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Smart Face Attendance' })).toBeVisible()
  await page.goto('/students')
  await expect(page).toHaveURL(/\/login$/)
})

test('cookie authentication survives refresh without browser storage tokens', async ({ page }) => {
  await page.goto('/login')
  await page.waitForLoadState('networkidle')
  await page.locator('#login-email').fill(auth.email)
  await page.locator('#login-password').fill(auth.password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/$/)
  await page.goto('/students')
  await expect(page.getByRole('heading', { name: 'Students' })).toBeVisible()
  const sessionCookie = (await page.context().cookies()).find((cookie) => cookie.name === 'attendance_session')
  expect(sessionCookie.httpOnly).toBeTruthy()
  expect(sessionCookie.path).toBe('/api')
  expect(sessionCookie.sameSite).toBe('Lax')
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Students' })).toBeVisible()
  const storage = await page.evaluate(() => ({
    local: ['authToken', 'authUser'].map((key) => localStorage.getItem(key)),
    session: ['authToken', 'authUser'].map((key) => sessionStorage.getItem(key)),
  }))
  expect(storage).toEqual({ local: [null, null], session: [null, null] })
})

test('logout clears the browser session and protected routes redirect again', async ({ page }) => {
  await openWithSignedInSession(page)
  await page.goto('/')
  const logoutResponse = page.waitForResponse((response) =>
    response.url().includes('/api/auth/logout') && response.request().method() === 'POST',
  )
  await page.getByRole('button', { name: 'Sign out' }).click()
  expect((await logoutResponse).status()).toBe(204)
  await expect(page).toHaveURL(/\/login$/)
  expect((await page.context().cookies()).some((cookie) => cookie.name === 'attendance_session')).toBeFalsy()
  await page.goto('/students')
  await expect(page).toHaveURL(/\/login$/)
})

for (const viewport of viewports) {
  test(`renders core pages at ${viewport.name}`, async ({ page }) => {
    await page.setViewportSize({ width: viewport.width, height: viewport.height })
    await openWithSignedInSession(page)

    const consoleErrors = []
    const failedRequests = []
    page.on('console', (message) => {
      if (message.type() === 'error') consoleErrors.push(message.text())
    })
    page.on('requestfailed', (request) => {
      failedRequests.push(`${request.url()}: ${request.failure()?.errorText || 'request failed'}`)
    })

    for (const route of ['/', '/attendance', '/students', '/classes', '/reports', '/settings']) {
      await page.goto(route)
      await expect(page.locator('#root')).not.toBeEmpty()
      await page.waitForLoadState('networkidle')
      const overflow = await page.evaluate(() =>
        document.documentElement.scrollWidth > document.documentElement.clientWidth,
      )
      expect(overflow, `horizontal overflow on ${route}`).toBeFalsy()
      const brokenImages = await page.locator('img').evaluateAll((images) =>
        images.filter((image) => !image.complete || image.naturalWidth === 0).map((image) => image.src),
      )
      expect(brokenImages, `broken images on ${route}`).toEqual([])
      await page.screenshot({
        path: `test-results/${viewport.name}-${route === '/' ? 'dashboard' : route.slice(1)}.png`,
        fullPage: true,
      })
    }

    expect(consoleErrors).toEqual([])
    expect(failedRequests).toEqual([])
  })

}

test('unknown route shows the application 404 page', async ({ page }) => {
  await openWithSignedInSession(page)
  await page.goto('/route-that-does-not-exist')
  await expect(page.getByText('The page you are looking for does not exist.')).toBeVisible()
})

test('mobile navigation opens and navigates to reports', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await openWithSignedInSession(page)
  await page.goto('/')
  await page.getByRole('button', { name: 'Open navigation menu' }).click()
  await page.getByRole('link', { name: 'Reports' }).click()
  await expect(page).toHaveURL(/\/reports$/)
})

test('legacy classes and students migrate while unverified sessions stay in browser storage', async ({ page }) => {
  const suffix = Date.now()
  const classId = `legacy-class-${suffix}`
  const studentId = `legacy-student-${suffix}`
  const sessionId = `legacy-session-${suffix}`
  await openWithSignedInSession(page, {
    classes: [
      { id: 'c1', name: 'Seed Class', teacherId: 't1', subjects: [], schedule: [] },
      { id: classId, name: 'Migrated Class', teacherId: '', subjects: ['Migrated Subject'], schedule: [] },
    ],
    students: [
      { id: 's1', studentCode: 'STU-001', name: 'Seed Student', email: 'seed@example.edu', classId: 'c1', rollNumber: 'SEED-1', registeredOn: '2026-01-01', attendance: {} },
      { id: studentId, studentCode: 'STU-900', name: 'Migrated Student', email: `migrated${suffix}@gmail.com`, classId, rollNumber: `MIG-${suffix}`, registeredOn: '2026-11-30', attendance: {}, faceRegistered: false },
    ],
    sessions: [
      { id: 'ss1', classId: 'c1', subject: 'Seed Subject', lecture: 'Seed lecture', date: '2026-01-01', startTime: '09:00', present: 1, late: 0, absent: 0, excused: 0 },
      { id: sessionId, classId, subject: 'Migrated Subject', lecture: 'Lecture 1', date: '2026-11-30', startTime: '09:00', present: 1, late: 0, absent: 0, excused: 0, records: [{ studentId, status: 'present' }] },
    ],
  })

  await page.goto('/classes')
  await expect(page.getByText('Migrated Class', { exact: true })).toBeVisible()
  await expect(page.getByText('Seed Class', { exact: true })).toHaveCount(0)
  await page.reload()
  await expect(page.getByText('Migrated Class', { exact: true })).toBeVisible()
  await expect(page.getByRole('status').filter({ hasText: 'legacy attendance sessions were kept' })).toBeVisible()
  const deferredSessions = await page.evaluate(() => JSON.parse(localStorage.getItem('attendanceSessions') || '[]'))
  expect(deferredSessions.some((session) => session.id === sessionId)).toBeTruthy()

  const deniedWrite = await page.evaluate(async (classId) => {
    const csrfResponse = await fetch('/api/auth/csrf', { credentials: 'include' })
    const { csrf_token } = await csrfResponse.json()
    return fetch('/api/attendance/sessions', {
      method: 'POST', credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf_token },
      body: JSON.stringify({ classId, subject: 'Test', lecture: 'Test', date: '2026-11-30', startTime: '09:00', present: 0, late: 0, absent: 0, excused: 0, records: [] }),
    }).then((response) => response.status)
  }, classId)
  expect(deniedWrite).toBe(403)

  await page.evaluate(async ({ studentId, classId }) => {
    const csrfResponse = await fetch('/api/auth/csrf', { credentials: 'include' })
    const { csrf_token } = await csrfResponse.json()
    for (const path of [`/api/attendance/students/${studentId}`, `/api/attendance/classes/${classId}`]) {
      await fetch(path, { method: 'DELETE', credentials: 'include', headers: { 'X-CSRF-Token': csrf_token } })
    }
  }, { studentId, classId })
})

test('public signup always creates staff, never an administrator', async ({ request }) => {
  const email = `signup${Date.now()}@example.org`
  const csrfResponse = await request.get('http://127.0.0.1:8000/api/auth/csrf')
  const { csrf_token } = await csrfResponse.json()
  const response = await request.post('http://127.0.0.1:8000/api/auth/register', {
    headers: { 'X-CSRF-Token': csrf_token },
    data: { name: 'New Staff', email, password: 'Secure-Second-123!', role: 'admin' },
  })
  expect(response.status()).toBe(201)
  const result = await response.json()
  expect(result.user.role).toBe('staff')
})

test('staff cannot see or call administrator location management', async ({ page }) => {
  await openWithSignedInSession(page)
  await expect(page.getByRole('link', { name: 'Classroom locations' })).toHaveCount(0)
  await page.goto('/admin/locations')
  await expect(page).toHaveURL('/')
  const status = await page.evaluate(async () => {
    const response = await fetch('/api/admin/locations', { credentials: 'include' })
    return response.status
  })
  expect(status).toBe(403)
})

test('signup form creates and signs in a staff account', async ({ page }) => {
  const email = `signupui${Date.now()}@example.org`
  await page.goto('/login')
  await page.getByRole('button', { name: 'Create a staff account' }).click()
  await page.locator('#login-name').fill('Signup User')
  await page.locator('#login-email').fill(email)
  await page.locator('#login-password').fill('Secure-UI-123!')
  await page.getByRole('button', { name: 'Create staff account' }).click()
  await expect(page).toHaveURL(/\/$/)
  const user = await page.evaluate(async () => {
    const response = await fetch('/api/auth/me', { credentials: 'include' })
    return response.json()
  })
  expect(user.role).toBe('staff')
  const storage = await page.evaluate(() => [localStorage.getItem('authToken'), sessionStorage.getItem('authToken')])
  expect(storage).toEqual([null, null])
})

test('class CRUD UI works', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 720 })
  await openWithSignedInSession(page)
  await page.goto('/classes')

  await page.getByRole('button', { name: 'Add class' }).click()
  await page.locator('#class-name').fill('Browser Test Class')
  await page.locator('#class-teacher-name').fill('Anand Teacher')
  await page.locator('#class-subjects').fill('Browser Test Subject')
  await page.getByRole('button', { name: 'Add class' }).last().click()
  await expect(page.getByText('Browser Test Class', { exact: true }).first()).toBeVisible()
  await expect(page.getByText('Anand Teacher', { exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Delete Browser Test Class' }).click()
  await page.getByRole('button', { name: 'Delete', exact: true }).click()
  await expect(page.getByText('Browser Test Class', { exact: true })).toBeHidden()
})
