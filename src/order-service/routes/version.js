'use strict'

const pkg = require('../package.json')

module.exports = async function (fastify, opts) {
  fastify.get('/version', async function (request, reply) {
    return { service: 'order-service', version: pkg.version }
  })
}
