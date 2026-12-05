const { test } = require('tap')
const { build } = require('../helper')
const packageJson = require('../../package.json')

test('version route', async (t) => {
  const app = await build(t)
  const res = await app.inject({
    method: 'GET',
    url: '/version'
  })
  t.equal(res.statusCode, 200)
  t.same(JSON.parse(res.payload), {
    service: 'order-service',
    version: packageJson.version
  })
})
