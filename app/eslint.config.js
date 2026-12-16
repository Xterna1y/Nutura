const { defineConfig } = require('eslint/config');
const expo = require('eslint-config-expo/flat');

module.exports = defineConfig([
  expo,
  { ignores: ['dist/*', '.expo/*', 'src/api/schema.d.ts'] },
  // "@contracts/*" is resolved by TypeScript and Metro. tsc reports a wrong path.
  { rules: { 'import/no-unresolved': ['error', { ignore: ['^@contracts/'] }], 'import/no-named-as-default-member': 'off' } },
  { files: ['jest.setup.js'], languageOptions: { globals: { jest: 'readonly' } } },
]);
