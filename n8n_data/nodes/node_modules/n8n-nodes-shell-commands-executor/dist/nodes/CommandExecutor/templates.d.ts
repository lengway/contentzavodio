export interface TemplateField {
    name: string;
    displayName: string;
    type: 'string' | 'number' | 'options';
    default?: string | number;
    options?: Array<{
        name: string;
        value: string;
    }>;
    required?: boolean;
    description?: string;
    placeholder?: string;
    typeOptions?: {
        rows?: number;
    };
}
export interface CommandTemplate {
    name: string;
    value: string;
    description: string;
    command: string;
    fields: TemplateField[];
    defaultTimeout?: number;
}
export declare const COMMAND_TEMPLATES: CommandTemplate[];
export declare function renderTemplate(template: CommandTemplate, values: Record<string, string | number>): string;
