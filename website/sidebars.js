// @ts-check

/** @type {import('@docusaurus/plugin-content-docs').SidebarsConfig} */
const sidebars = {
  docsSidebar: [
    'index',
    'getting-started',
    {
      type: 'category',
      label: 'Guides',
      collapsed: false,
      items: [
        'guides/wire-format',
        'guides/embedded-messages',
        'guides/unit-testing',
        'examples/telemetry-walkthrough',
      ],
    },
    {
      type: 'category',
      label: 'API Reference',
      collapsed: false,
      link: {
        type: 'doc',
        id: 'reference/index',
      },
      items: [
        'reference/status-codes',
        {
          type: 'category',
          label: 'PLC Data Types',
          items: [
            'reference/types/LProto_typeDiagnostics',
            'reference/types/LProto_typeField',
          ],
        },
        {
          type: 'category',
          label: 'Encoder Blocks',
          items: [
            'reference/encoder/LProto_EncodeMessage',
            'reference/encoder/LProto_EncodeField',
            'reference/encoder/LProto_EncodeVarint',
            'reference/encoder/LProto_ConvertZigZag',
            'reference/encoder/LProto_EncodeFixed32',
            'reference/encoder/LProto_EncodeFixed64',
            'reference/encoder/LProto_EncodeString',
            'reference/encoder/LProto_EncodeBytes',
          ],
        },
        {
          type: 'category',
          label: 'Decoder Blocks',
          items: [
            'reference/decoder/LProto_DecodeMessage',
            'reference/decoder/LProto_DecodeField',
            'reference/decoder/LProto_DecodeVarint',
            'reference/decoder/LProto_ConvertUnZigZag',
            'reference/decoder/LProto_DecodeFixed32',
            'reference/decoder/LProto_DecodeFixed64',
            'reference/decoder/LProto_DecodeString',
            'reference/decoder/LProto_DecodeBytes',
            'reference/decoder/LProto_FindFieldIndex',
            'reference/decoder/LProto_SkipUnknownField',
          ],
        },
      ],
    },
  ],
};

module.exports = sidebars;
