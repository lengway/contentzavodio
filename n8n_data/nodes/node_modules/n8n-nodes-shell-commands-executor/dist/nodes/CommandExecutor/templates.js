"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.COMMAND_TEMPLATES = void 0;
exports.renderTemplate = renderTemplate;
exports.COMMAND_TEMPLATES = [
    {
        name: 'System Information',
        value: 'systemInfo',
        description: 'Get system information including OS, disk usage, and memory',
        command: 'uname -a && echo "\\n--- Disk Usage ---" && df -h && echo "\\n--- Memory ---" && free -m 2>/dev/null || vm_stat',
        fields: [],
        defaultTimeout: 10,
    },
    {
        name: 'List Files',
        value: 'listFiles',
        description: 'List files and directories in a specified path',
        command: 'ls {{options}} "{{path}}"',
        fields: [
            {
                displayName: 'Path',
                name: 'path',
                type: 'string',
                default: '.',
                required: true,
                description: 'The directory path to list',
                placeholder: '/path/to/directory',
            },
            {
                displayName: 'Options',
                name: 'options',
                type: 'options',
                default: '-lah',
                options: [
                    { name: 'All Files Including Hidden (-A)', value: '-a' },
                    { name: 'Basic List', value: '' },
                    { name: 'Human Readable Sizes (-Lh)', value: '-lh' },
                    { name: 'Long Format (-L)', value: '-l' },
                    { name: 'Long Format with Hidden Files (-Lah)', value: '-lah' },
                ],
                description: 'Ls command options',
            },
        ],
        defaultTimeout: 10,
    },
    {
        name: 'Read File',
        value: 'readFile',
        description: 'Read the contents of a file',
        command: 'cat "{{filepath}}"',
        fields: [
            {
                displayName: 'File Path',
                name: 'filepath',
                type: 'string',
                default: '',
                required: true,
                description: 'Full path to the file to read',
                placeholder: '/path/to/file.txt',
            },
        ],
        defaultTimeout: 10,
    },
    {
        name: 'Find Files',
        value: 'findFiles',
        description: 'Find files matching a pattern',
        command: 'find "{{path}}" -name "{{pattern}}"',
        fields: [
            {
                displayName: 'Search Path',
                name: 'path',
                type: 'string',
                default: '.',
                required: true,
                description: 'Directory to search in',
                placeholder: '/path/to/search',
            },
            {
                displayName: 'Pattern',
                name: 'pattern',
                type: 'string',
                default: '*',
                required: true,
                description: 'File name pattern to match (use * as wildcard)',
                placeholder: '*.txt',
            },
        ],
        defaultTimeout: 30,
    },
    {
        name: 'Process List',
        value: 'processList',
        description: 'List running processes, optionally filtered',
        command: 'ps aux{{#filter}} | grep "{{filter}}"{{/filter}}',
        fields: [
            {
                displayName: 'Filter',
                name: 'filter',
                type: 'string',
                default: '',
                description: 'Optional: Filter processes by name or command',
                placeholder: 'node',
            },
        ],
        defaultTimeout: 10,
    },
    {
        name: 'Network Ping',
        value: 'networkPing',
        description: 'Ping a host to check connectivity',
        command: 'ping -c {{count}} "{{host}}"',
        fields: [
            {
                displayName: 'Host',
                name: 'host',
                type: 'string',
                default: '',
                required: true,
                description: 'Hostname or IP address to ping',
                placeholder: 'google.com',
            },
            {
                displayName: 'Count',
                name: 'count',
                type: 'number',
                default: 4,
                required: true,
                description: 'Number of packets to send',
            },
        ],
        defaultTimeout: 30,
    },
    {
        name: 'HTTP Request (Curl)',
        value: 'httpRequest',
        description: 'Make an HTTP request using curl',
        command: 'curl {{options}} "{{url}}"',
        fields: [
            {
                displayName: 'URL',
                name: 'url',
                type: 'string',
                default: '',
                required: true,
                description: 'The URL to request',
                placeholder: 'https://api.example.com/data',
            },
            {
                displayName: 'Options',
                name: 'options',
                type: 'string',
                default: '-s',
                description: 'Curl options (e.g., -s for silent, -L to follow redirects)',
                placeholder: '-s -L',
            },
        ],
        defaultTimeout: 30,
    },
    {
        name: 'Disk Usage',
        value: 'diskUsage',
        description: 'Show disk usage for a path',
        command: 'du -sh "{{path}}"',
        fields: [
            {
                displayName: 'Path',
                name: 'path',
                type: 'string',
                default: '.',
                required: true,
                description: 'Path to check disk usage',
                placeholder: '/path/to/check',
            },
        ],
        defaultTimeout: 30,
    },
    {
        name: 'Execute Python Code',
        value: 'pythonCode',
        description: 'Execute Python code or script file',
        command: '{{interpreter}} {{#mode_file}}"{{file}}" {{args}}{{/mode_file}}{{#mode_code}}-c \'{{code}}\' {{args}}{{/mode_code}}',
        fields: [
            {
                displayName: 'Execution Mode',
                name: 'mode',
                type: 'options',
                default: 'code',
                options: [
                    { name: 'Inline Code', value: 'code' },
                    { name: 'File Path', value: 'file' },
                ],
                description: 'Execute inline code or run a Python file',
            },
            {
                displayName: 'Python Interpreter',
                name: 'interpreter',
                type: 'options',
                default: 'python3',
                options: [
                    { name: 'Python 3', value: 'python3' },
                    { name: 'Python', value: 'python' },
                ],
                description: 'Python interpreter to use',
            },
            {
                displayName: 'Code',
                name: 'code',
                type: 'string',
                typeOptions: {
                    rows: 5,
                },
                default: 'print("Hello from Python!")',
                description: 'Python code to execute. Note: Dependencies must be installed on the system.',
                placeholder: 'print("Hello, World!")',
            },
            {
                displayName: 'File Path',
                name: 'file',
                type: 'string',
                default: '',
                description: 'Path to Python script file',
                placeholder: '/path/to/script.py',
            },
            {
                displayName: 'Arguments',
                name: 'args',
                type: 'string',
                default: '',
                description: 'Additional command line arguments',
                placeholder: '--verbose',
            },
        ],
        defaultTimeout: 60,
    },
    {
        name: 'Execute Node.js Code',
        value: 'nodejsCode',
        description: 'Execute Node.js code or script file',
        command: 'node {{#mode_file}}"{{file}}" {{args}}{{/mode_file}}{{#mode_code}}-e \'{{code}}\' {{args}}{{/mode_code}}',
        fields: [
            {
                displayName: 'Execution Mode',
                name: 'mode',
                type: 'options',
                default: 'code',
                options: [
                    { name: 'Inline Code', value: 'code' },
                    { name: 'File Path', value: 'file' },
                ],
                description: 'Execute inline code or run a JavaScript file',
            },
            {
                displayName: 'Code',
                name: 'code',
                type: 'string',
                typeOptions: {
                    rows: 5,
                },
                default: 'console.log("Hello from Node.js!")',
                description: 'JavaScript code to execute',
                placeholder: 'console.log("Hello, World!")',
            },
            {
                displayName: 'File Path',
                name: 'file',
                type: 'string',
                default: '',
                description: 'Path to JavaScript file',
                placeholder: '/path/to/script.js',
            },
            {
                displayName: 'Arguments',
                name: 'args',
                type: 'string',
                default: '',
                description: 'Additional command line arguments',
                placeholder: '--experimental-modules',
            },
        ],
        defaultTimeout: 60,
    },
];
function escapeForShell(str) {
    return str.replace(/'/g, "'\\''");
}
function renderTemplate(template, values) {
    var _a, _b;
    let command = template.command;
    if (values['mode']) {
        if (values['mode'] === 'file') {
            values['mode_file'] = 'true';
            values['mode_code'] = '';
        }
        else if (values['mode'] === 'code') {
            values['mode_file'] = '';
            values['mode_code'] = 'true';
        }
    }
    command = command.replace(/\{\{#(\w+)\}\}([\s\S]*?)\{\{\/\1\}\}/g, (match, fieldName, content) => {
        const value = values[fieldName];
        return value ? content : '';
    });
    command = command.replace(/\{\{\^(\w+)\}\}([\s\S]*?)\{\{\/\1\}\}/g, (match, fieldName, content) => {
        const value = values[fieldName];
        return !value ? content : '';
    });
    for (const field of template.fields) {
        const value = (_b = (_a = values[field.name]) !== null && _a !== void 0 ? _a : field.default) !== null && _b !== void 0 ? _b : '';
        const placeholder = `{{${field.name}}}`;
        const escaped = field.name === 'code' ? escapeForShell(String(value)) : String(value);
        command = command.split(placeholder).join(escaped);
    }
    for (const [key, value] of Object.entries(values)) {
        if (!template.fields.some(f => f.name === key)) {
            const placeholder = `{{${key}}}`;
            command = command.split(placeholder).join(String(value));
        }
    }
    return command;
}
//# sourceMappingURL=templates.js.map