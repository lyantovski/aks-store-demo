'use strict'

const { test } = require('tap')
const Fastify = require('fastify')
const versionRoute = require('../../routes/version')
const pkg = require('../../package.json')

// Test for GET /version

test('GET /version returns service name and version', async (t) => {
  const app = Fastify()
  app.register(versionRoute)
  t.teardown(app.close.bind(app))

  const res = await app.inject({
    method: 'GET',
    url: '/version'
  })

  t.equal(res.statusCode, 200)
  t.same(JSON.parse(res.payload), {
    service: 'order-service',
    version: pkg.version
  })
})
