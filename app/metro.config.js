const path = require('path');
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);
// The shared codes live outside app/, so Metro has to be told to look there.
config.watchFolders = [...(config.watchFolders ?? []), path.resolve(__dirname, '../contracts')];

module.exports = config;
