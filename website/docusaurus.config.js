// @ts-check
const { themes: prismThemes } = require('prism-react-renderer');

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'simatic-protobuf (LProto)',
  tagline: 'Deterministic Protocol Buffers (proto3) encoder & decoder in SCL for SIMATIC S7-1500',
  favicon: 'img/logo.png',

  url: 'https://lassehedeby.github.io',
  baseUrl: '/simatic-protobuf/',

  organizationName: 'LasseHedeby',
  projectName: 'simatic-protobuf',
  trailingSlash: false,

  onBrokenLinks: 'throw',

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  markdown: {
    // Parse .md files as pure CommonMark so HTML comments and < / > comparisons stay compatible
    // with the offline WeasyPrint PDF manual and TIA Portal Shift+F1 builder.
    format: 'md',
    mermaid: true,
    hooks: {
      onBrokenMarkdownLinks: 'throw',
    },
  },

  themes: ['@docusaurus/theme-mermaid'],

  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          path: '../docs',
          routeBasePath: '/',
          sidebarPath: './sidebars.js',
          editUrl: ({ docPath }) =>
            `https://github.com/LasseHedeby/simatic-protobuf/edit/main/docs/${docPath}`,
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      }),
    ],
  ],

  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      colorMode: {
        defaultMode: 'light',
        respectPrefersColorScheme: true,
      },
      navbar: {
        title: 'LProto',
        logo: {
          alt: 'LProto Logo',
          src: 'img/logo.png',
        },
        items: [
          { to: '/getting-started', label: 'Getting Started', position: 'left' },
          { to: '/guides/wire-format', label: 'Guides', position: 'left' },
          { to: '/reference', label: 'API Reference', position: 'left' },
          {
            href: 'https://github.com/LasseHedeby/simatic-protobuf/releases',
            label: 'Releases (PDF & TIA Help)',
            position: 'right',
          },
          {
            href: 'https://github.com/LasseHedeby/simatic-protobuf',
            label: 'GitHub',
            position: 'right',
          },
        ],
      },
      footer: {
        style: 'dark',
        links: [
          {
            title: 'Documentation',
            items: [
              { label: 'Getting Started', to: '/getting-started' },
              { label: 'Wire Format & Internals', to: '/guides/wire-format' },
              { label: 'Bytes & Sub-Messages', to: '/guides/embedded-messages' },
              { label: 'API Reference', to: '/reference' },
            ],
          },
          {
            title: 'Shipped Artifacts',
            items: [
              {
                label: 'GitHub Releases (Sources, PDF & Shift+F1)',
                href: 'https://github.com/LasseHedeby/simatic-protobuf/releases',
              },
              {
                label: 'Status & Error Codes',
                to: '/reference/status-codes',
              },
            ],
          },
          {
            title: 'Project',
            items: [
              {
                label: 'GitHub Repository',
                href: 'https://github.com/LasseHedeby/simatic-protobuf',
              },
              {
                label: 'Issues',
                href: 'https://github.com/LasseHedeby/simatic-protobuf/issues',
              },
            ],
          },
        ],
        copyright: `Copyright © ${new Date().getFullYear()} Lasse Hamer Hedeby. Released under the MIT License.`,
      },
      prism: {
        theme: prismThemes.github,
        darkTheme: prismThemes.dracula,
        additionalLanguages: ['protobuf', 'pascal'],
      },
      mermaid: {
        theme: { light: 'neutral', dark: 'dark' },
      },
    }),
};

module.exports = config;
