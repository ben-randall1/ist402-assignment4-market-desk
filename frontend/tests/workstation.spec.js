import { test, expect } from '@playwright/test'

test('recorded chart, unavailable source, receipt replay, and persistent backtest', async ({ page }) => {
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto('/')
  await expect(page.getByRole('alert')).toContainText('UNAVAILABLE')
  await expect(page.locator('.indicator-legend')).toContainText('SMA 3')
  await expect(page.locator('.indicator-legend')).toContainText('SMA 8')
  await expect(page.locator('.quote')).not.toContainText('—')
  await expect(page.locator('canvas').first()).toBeVisible()
  await expect(page.locator('.feed-control button')).toBeDisabled()
  await expect(page.getByTestId('account-result')).toContainText('SIMULATED')
  await page.getByRole('button',{name:'Replay record'}).click()
  await expect(page.locator('.banner.replay')).toContainText('RECORDED REPLAY')
  await expect(page.locator('.banner.replay')).toContainText(/Receipt [1-9]/,{timeout:10000})
  await expect(page.getByTestId('account-result')).toContainText('Recorded prefix account')
  await page.getByRole('button',{name:'Stored view',exact:true}).click()
  await expect(page.locator('.banner.replay')).toHaveCount(0)
  await page.getByRole('button',{name:'Run historical backtest'}).click()
  await expect(page.getByTestId('account-result')).toContainText('Frozen historical backtest #')
  await expect(page.getByRole('img',{name:'Backtest account equity by receipt order'})).toBeVisible()
  await expect(page.getByRole('table',{name:'Simulated order history'})).toContainText('filled')
  const before=await page.getByTestId('account-result').locator('.account-grid').textContent()
  await page.reload()
  await page.getByLabel('Saved backtest').selectOption({index:1})
  await expect(page.getByTestId('account-result').locator('.account-grid')).toHaveText(before)
  expect(errors).toEqual([])
})

test('validation, instrument switching, and narrow-screen layout', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('INSTRUMENT',{exact:true}).selectOption('BTC-USD')
  await expect(page.locator('.ticker')).toHaveText('BTC-USD')
  await expect(page.getByTestId('account-result')).toContainText('Journal account · BTC-USD')
  await page.getByLabel('Fast SMA',{exact:true}).fill('9')
  await page.getByRole('button',{name:'Run historical backtest'}).click()
  await expect(page.getByRole('alert').last()).toContainText('Backtest rejected')
  await page.setViewportSize({width:390,height:844})
  await expect(page.getByRole('button',{name:'Run historical backtest'})).toBeVisible()
  const dimensions=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,width:innerWidth}))
  expect(dimensions.scroll).toBeLessThanOrEqual(dimensions.width)
})

test('real unavailable AI controls fail visibly and never arm a bot or open a microphone', async ({page})=>{
  await page.goto('/')
  const ai=page.getByRole('region',{name:'AI decisions and interaction'})
  await expect(ai).toContainText('server key not configured')
  await ai.getByRole('button',{name:'Preview AI decision'}).click()
  await expect(page.getByTestId('ai-result')).toContainText('UNAVAILABLE')
  await page.waitForTimeout(2200) // Cross two real WebSocket snapshot updates.
  await expect(page.getByTestId('ai-result')).toContainText('UNAVAILABLE')
  await ai.getByRole('button',{name:'Start paper bot'}).click()
  await expect(ai.getByRole('alert')).toContainText('Bot unavailable')
  await ai.getByRole('button',{name:'Ask workstation',exact:true}).click()
  await expect(ai.getByRole('alert')).toContainText('OPENAI_API_KEY')
  await ai.getByRole('button',{name:'Interpret chart image'}).click()
  await expect(ai.getByRole('img',{name:'Actual chart PNG sent for vision interpretation'})).toBeVisible()
  await expect(ai.getByRole('alert')).toContainText('OPENAI_API_KEY')
  await ai.getByRole('button',{name:'Start live speech'}).click()
  await expect(page.getByTestId('voice-status')).toContainText('failed')
  await expect(ai.getByRole('alert').last()).toContainText('No microphone opened')
  await expect(ai).toContainText('BOT STOPPED')
})

test('mocked text and vision responses show pinned provenance and send an actual PNG', async ({page})=>{
  let image=''
  await page.route('**/api/ai/chat',async route=>{
    const body=route.request().postDataJSON()
    await route.fulfill({json:{text:'MOCKED PROVIDER: the selected account is simulated.',model:'mock-only',response_id:'mock-chat',through:body.through,mode:body.mode}})
  })
  await page.route('**/api/ai/vision',async route=>{
    const body=route.request().postDataJSON();image=body.image
    await route.fulfill({json:{text:'MOCKED VISION: chart image received; this is a test response.',model:'mock-only',response_id:'mock-vision',through:body.through,mode:body.mode,image_sha256:'mock-hash'}})
  })
  await page.goto('/')
  const ai=page.getByRole('region',{name:'AI decisions and interaction'})
  await expect(ai.getByRole('button',{name:'Ask workstation',exact:true})).toBeEnabled()
  await ai.getByRole('button',{name:'Ask workstation',exact:true}).click()
  await expect(ai).toContainText('MOCKED PROVIDER')
  await ai.getByRole('button',{name:'Interpret chart image'}).click()
  await expect(ai).toContainText('MOCKED VISION')
  await page.waitForTimeout(2200)
  await expect(ai).toContainText('MOCKED PROVIDER')
  await expect(ai).toContainText('MOCKED VISION')
  expect(image).toMatch(/^data:image\/png;base64,iVBOR/)
  expect(image.length).toBeGreaterThan(1000)
  await expect(ai).toContainText('Chat · stored · receipt 200')
  // An answer for an old instrument must not repopulate the newly selected view.
  await page.unroute('**/api/ai/chat')
  let release
  const gate=new Promise(resolve=>{release=resolve})
  await page.route('**/api/ai/chat',async route=>{await gate;await route.fulfill({json:{text:'STALE AAPL ANSWER',model:'mock-only',through:200,mode:'stored'}})})
  await Promise.all([page.waitForRequest('**/api/ai/chat'),ai.getByRole('button',{name:'Ask workstation',exact:true}).click()])
  await page.getByLabel('INSTRUMENT',{exact:true}).selectOption('BTC-USD')
  release()
  await expect(ai.getByRole('button',{name:'Ask workstation',exact:true})).toBeEnabled()
  await expect(ai).not.toContainText('STALE AAPL ANSWER')
  await page.setViewportSize({width:390,height:844})
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
})

test('mocked WebRTC negotiation failure releases every microphone track',async({page})=>{
  await page.addInitScript(()=>{
    window.__stopped=0;window.__peerClosed=0
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>({getTracks:()=>[{stop:()=>window.__stopped++}]})})
    window.RTCPeerConnection=class {
      addTrack(){} createDataChannel(){return {close(){}}}
      async createOffer(){return {sdp:'v=0\r\nmock-offer'}} async setLocalDescription(){}
      close(){window.__peerClosed++}
    }
  })
  await page.route('**/api/ai/status?*',async route=>{
    const response=await route.fetch();const body=await response.json();body.provider.configured=true
    await route.fulfill({json:body})
  })
  await page.route('**/api/ai/audio',route=>route.fulfill({status:503,json:{detail:'MOCKED audio session failure'}}))
  await page.goto('/')
  const ai=page.getByRole('region',{name:'AI decisions and interaction'})
  await expect(ai).toContainText('OpenAI configured')
  await ai.getByRole('button',{name:'Start live speech'}).click()
  await expect(page.getByTestId('voice-status')).toContainText('failed')
  await expect(ai.getByRole('alert')).toContainText('MOCKED audio session failure')
  expect(await page.evaluate(()=>({tracks:window.__stopped,peers:window.__peerClosed}))).toEqual({tracks:1,peers:1})
})

test('mocked connected speech displays transcript and Stop releases media',async({page})=>{
  await page.addInitScript(()=>{
    window.__stopped=0;window.__peerClosed=0
    Object.defineProperty(navigator.mediaDevices,'getUserMedia',{value:async()=>({getTracks:()=>[{stop:()=>window.__stopped++}]})})
    window.RTCPeerConnection=class {
      addTrack(){} createDataChannel(){this.dc={close(){}};return this.dc}
      async createOffer(){return {sdp:'v=0\r\nmock-offer'}} async setLocalDescription(){}
      async setRemoteDescription(){this.connectionState='connected';this.onconnectionstatechange();this.dc.onmessage({data:JSON.stringify({type:'response.output_audio_transcript.delta',delta:'MOCKED speech transcript; no live audio.'})})}
      close(){window.__peerClosed++}
    }
  })
  await page.route('**/api/ai/status?*',async route=>{
    const response=await route.fetch();const body=await response.json();body.provider.configured=true
    await route.fulfill({json:body})
  })
  await page.route('**/api/ai/audio',route=>route.fulfill({json:{sdp:'v=0\r\nmock-answer'}}))
  await page.goto('/')
  const ai=page.getByRole('region',{name:'AI decisions and interaction'})
  await expect(ai).toContainText('OpenAI configured')
  await ai.getByRole('button',{name:'Start live speech'}).click()
  await expect(page.getByTestId('voice-status')).toContainText('connected')
  await expect(ai).toContainText('MOCKED speech transcript; no live audio.')
  await page.waitForTimeout(2200)
  await expect(page.getByTestId('voice-status')).toContainText('connected')
  await ai.getByRole('button',{name:'Stop speech',exact:true}).click()
  await expect(page.getByTestId('voice-status')).toContainText('idle')
  expect(await page.evaluate(()=>({tracks:window.__stopped,peers:window.__peerClosed}))).toEqual({tracks:1,peers:1})
})
