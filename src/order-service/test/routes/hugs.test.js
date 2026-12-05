'use strict'

const { test } = require('tap')
const { build } = require('../helper')

// Test GET /hugs route

test('GET /hugs returns { hugs: "hugs" }', async (t) => {
  const app = await build(t)

  const res = await app.inject({
    method: 'GET',
    url: '/hugs'
  })

  t.equal(res.statusCode, 200)
  t.same(JSON.parse(res.payload), { hugs: 'hugs' })
})
