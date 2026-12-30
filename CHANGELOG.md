# Changelog

## [2.2.1](https://github.com/timonwong/cyksuid/compare/v2.2.0...v2.2.1) (2026-12-30)


### Bug Fixes

* invoke uv tools through Python modules ([#65](https://github.com/timonwong/cyksuid/issues/65)) ([2cd5b45](https://github.com/timonwong/cyksuid/commit/2cd5b4578c3f19c2bc84f697d9cc6ea308081a4f))


### Miscellaneous Chores

* migrate dev workflow to uv, clean up configs, and add AGENTS.md ([#63](https://github.com/timonwong/cyksuid/issues/63)) ([d76552c](https://github.com/timonwong/cyksuid/commit/d76552c0524f1650bdf69ecea2b4e1221d99347b))

## [2.2.0](https://github.com/timonwong/cyksuid/compare/v2.1.1...v2.2.0) (2026-12-29)


### Performance Improvements

* accelerate Base62 conversion and add opt-in FastGenerator ([#57](https://github.com/timonwong/cyksuid/issues/57)) ([d4a1432](https://github.com/timonwong/cyksuid/commit/d4a1432cf3261b5384478dd43a85414cd9f7cfd7))
* speed up Base62 encoding and avoid FastGenerator payload slices ([#60](https://github.com/timonwong/cyksuid/issues/60)) ([08dffc0](https://github.com/timonwong/cyksuid/commit/08dffc0e25455e6d1cdc02f2fc9c0f5335663ab5))
