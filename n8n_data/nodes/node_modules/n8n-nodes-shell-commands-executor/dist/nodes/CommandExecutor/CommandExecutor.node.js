"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.CommandExecutor = void 0;
const n8n_workflow_1 = require("n8n-workflow");
const child_process_1 = require("child_process");
const util_1 = require("util");
const templates_1 = require("./templates");
const execAsync = (0, util_1.promisify)(child_process_1.exec);
class CommandExecutor {
    constructor() {
        this.description = {
            displayName: 'Command Executor',
            name: 'commandExecutor',
            icon: { light: 'file:commandExecutor.svg', dark: 'file:commandExecutor.dark.svg' },
            group: ['transform'],
            version: 1,
            description: 'Execute shell commands on self-hosted n8n instances',
            defaults: {
                name: 'Command Executor',
            },
            inputs: [n8n_workflow_1.NodeConnectionTypes.Main],
            outputs: [n8n_workflow_1.NodeConnectionTypes.Main],
            usableAsTool: true,
            properties: [
                {
                    displayName: 'Mode',
                    name: 'mode',
                    type: 'options',
                    options: [
                        {
                            name: 'Generic Command',
                            value: 'generic',
                            description: 'Execute any shell command',
                        },
                        {
                            name: 'Template',
                            value: 'template',
                            description: 'Use a pre-configured command template',
                        },
                    ],
                    default: 'generic',
                    description: 'Choose how to specify the command',
                },
                {
                    displayName: 'Security Warning',
                    name: 'securityNotice',
                    type: 'notice',
                    default: '',
                    displayOptions: {
                        show: {
                            mode: ['generic'],
                        },
                    },
                },
                {
                    displayName: 'Command',
                    name: 'command',
                    type: 'string',
                    typeOptions: {
                        rows: 4,
                    },
                    default: '',
                    required: true,
                    displayOptions: {
                        show: {
                            mode: ['generic'],
                        },
                    },
                    placeholder: 'echo "Hello, World!"',
                    description: 'The shell command to execute. Use with caution!.',
                },
                {
                    displayName: 'Template',
                    name: 'template',
                    type: 'options',
                    options: templates_1.COMMAND_TEMPLATES.map((t) => ({
                        name: t.name,
                        value: t.value,
                        description: t.description,
                    })),
                    default: '',
                    required: true,
                    displayOptions: {
                        show: {
                            mode: ['template'],
                        },
                    },
                    description: 'Select a command template',
                },
                ...templates_1.COMMAND_TEMPLATES.flatMap((template) => template.fields.map((field) => {
                    var _a, _b, _c, _d;
                    return ({
                        displayName: field.displayName,
                        name: `template_${template.value}_${field.name}`,
                        type: field.type,
                        default: (_a = field.default) !== null && _a !== void 0 ? _a : '',
                        required: (_b = field.required) !== null && _b !== void 0 ? _b : false,
                        description: (_c = field.description) !== null && _c !== void 0 ? _c : '',
                        placeholder: (_d = field.placeholder) !== null && _d !== void 0 ? _d : '',
                        ...(field.options ? { options: field.options } : {}),
                        ...(field.typeOptions ? { typeOptions: field.typeOptions } : {}),
                        displayOptions: {
                            show: {
                                mode: ['template'],
                                template: [template.value],
                            },
                        },
                    });
                })),
                {
                    displayName: 'Working Directory',
                    name: 'workingDirectory',
                    type: 'string',
                    default: '',
                    description: 'Working directory for command execution (optional)',
                    placeholder: '/path/to/directory',
                },
                {
                    displayName: 'Timeout (Seconds)',
                    name: 'timeout',
                    type: 'number',
                    default: 30,
                    description: 'Maximum time to wait for command completion',
                    typeOptions: {
                        minValue: 1,
                        maxValue: 300,
                    },
                },
                {
                    displayName: 'Environment Variables',
                    name: 'envVars',
                    type: 'fixedCollection',
                    typeOptions: {
                        multipleValues: true,
                    },
                    default: {},
                    options: [
                        {
                            name: 'values',
                            displayName: 'Variable',
                            values: [
                                {
                                    displayName: 'Name',
                                    name: 'name',
                                    type: 'string',
                                    default: '',
                                    description: 'Environment variable name',
                                },
                                {
                                    displayName: 'Value',
                                    name: 'value',
                                    type: 'string',
                                    default: '',
                                    description: 'Environment variable value',
                                },
                            ],
                        },
                    ],
                    description: 'Custom environment variables for the command',
                },
            ],
        };
    }
    async execute() {
        const items = this.getInputData();
        const returnData = [];
        for (let itemIndex = 0; itemIndex < items.length; itemIndex++) {
            try {
                const mode = this.getNodeParameter('mode', itemIndex);
                const timeout = this.getNodeParameter('timeout', itemIndex, 30);
                const workingDirectory = this.getNodeParameter('workingDirectory', itemIndex, '');
                const envVarsConfig = this.getNodeParameter('envVars', itemIndex, {
                    values: [],
                });
                let command;
                if (mode === 'generic') {
                    command = this.getNodeParameter('command', itemIndex);
                    if (!command.trim()) {
                        throw new n8n_workflow_1.NodeOperationError(this.getNode(), 'Command cannot be empty', { itemIndex });
                    }
                }
                else {
                    const templateValue = this.getNodeParameter('template', itemIndex);
                    const template = templates_1.COMMAND_TEMPLATES.find((t) => t.value === templateValue);
                    if (!template) {
                        throw new n8n_workflow_1.NodeOperationError(this.getNode(), `Template not found: ${templateValue}`, { itemIndex });
                    }
                    const fieldValues = {};
                    for (const field of template.fields) {
                        const paramName = `template_${templateValue}_${field.name}`;
                        fieldValues[field.name] = this.getNodeParameter(paramName, itemIndex, field.default);
                    }
                    command = (0, templates_1.renderTemplate)(template, fieldValues);
                }
                const env = { ...process.env };
                if (envVarsConfig.values && envVarsConfig.values.length > 0) {
                    for (const envVar of envVarsConfig.values) {
                        if (envVar.name) {
                            env[envVar.name] = envVar.value;
                        }
                    }
                }
                const startTime = Date.now();
                const execOptions = {
                    timeout: timeout * 1000,
                    env,
                    maxBuffer: 10 * 1024 * 1024,
                };
                if (workingDirectory) {
                    execOptions.cwd = workingDirectory;
                }
                let stdout = '';
                let stderr = '';
                let error = null;
                let exitCode = 0;
                try {
                    const result = await execAsync(command, execOptions);
                    stdout = String(result.stdout);
                    stderr = String(result.stderr);
                }
                catch (execError) {
                    const err = execError;
                    error = err;
                    stdout = err.stdout ? (Buffer.isBuffer(err.stdout) ? err.stdout.toString() : err.stdout) : '';
                    stderr = err.stderr ? (Buffer.isBuffer(err.stderr) ? err.stderr.toString() : err.stderr) : '';
                    exitCode = err.code || 1;
                    if (!this.continueOnFail()) {
                        throw new n8n_workflow_1.NodeOperationError(this.getNode(), `Command failed with exit code ${exitCode}: ${stderr || err.message}`, {
                            itemIndex,
                            description: `Command: ${command}`,
                        });
                    }
                }
                const executionTime = Date.now() - startTime;
                returnData.push({
                    json: {
                        command,
                        exitCode,
                        stdout,
                        stderr,
                        executionTimeMs: executionTime,
                        success: exitCode === 0,
                        ...(error ? { error: error.message } : {}),
                    },
                    pairedItem: itemIndex,
                });
            }
            catch (error) {
                if (this.continueOnFail()) {
                    returnData.push({
                        json: {
                            error: error.message,
                            success: false,
                        },
                        pairedItem: itemIndex,
                    });
                }
                else {
                    if (error.context) {
                        error.context.itemIndex = itemIndex;
                        throw error;
                    }
                    throw new n8n_workflow_1.NodeOperationError(this.getNode(), error, {
                        itemIndex,
                    });
                }
            }
        }
        return [returnData];
    }
}
exports.CommandExecutor = CommandExecutor;
//# sourceMappingURL=CommandExecutor.node.js.map