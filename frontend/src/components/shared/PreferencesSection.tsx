import { useId } from 'react';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import {
  ACCOMMODATION_LEVELS,
  ACTIVITY_PREFERENCES,
  ATTRACTION_CATEGORIES,
  BUDGET_PREFERENCES,
  GROUP_TRAVEL_PREFERENCES,
  TRANSPORT_MODES,
  TRAVEL_STYLES,
} from '@/constants/planning';
import type { PreferenceEdits } from '@/lib/planning-form';

type Option<Value> = { value: Value; label: string };
const EMPTY = 'travelplanner:unset';

export function ChoiceField<Value extends string | number>({
  label,
  options,
  value = [],
  onChange,
  max = Infinity,
  disabled = false,
}: {
  label: string;
  options: readonly Option<Value>[];
  value?: Value[] | null;
  onChange: (value: Value[]) => void;
  max?: number;
  disabled?: boolean;
}) {
  const id = useId();
  const values = value ?? [];
  const choices = [
    ...options,
    ...values
      .filter((item) => !options.some((option) => option.value === item))
      .map((item) => ({
        value: item,
        label: String(item),
      })),
  ];

  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium">{label}</legend>
      <div className="flex flex-wrap gap-2">
        {choices.map(({ value, label }, index) => {
          const selected = values.includes(value);
          return (
            <label
              key={value}
              htmlFor={`${id}-${index}`}
              className="inline-flex cursor-pointer items-center gap-2 rounded-lg border bg-card px-3 py-2 text-sm has-[[data-state=checked]]:border-primary/40 has-[[data-state=checked]]:bg-muted"
            >
              <Checkbox
                id={`${id}-${index}`}
                checked={selected}
                disabled={disabled || (!selected && values.length >= max)}
                onCheckedChange={(checked) =>
                  onChange(
                    checked
                      ? [...values, value]
                      : values.filter((item) => item !== value),
                  )
                }
              />
              <span>{label}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

function PreferenceSelect({
  label,
  options,
  value,
  onChange,
  disabled,
}: {
  label: string;
  options: readonly Option<string>[];
  value?: string | null;
  onChange: (value: string | null) => void;
  disabled: boolean;
}) {
  const id = useId();
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <Select
        value={value || EMPTY}
        disabled={disabled}
        onValueChange={(option) => onChange(option === EMPTY ? null : option)}
      >
        <SelectTrigger id={id}>
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value={EMPTY}>无偏好</SelectItem>
          {value && !options.some((option) => option.value === value) && (
            <SelectItem value={value}>{value}</SelectItem>
          )}
          {options.map(({ value, label }) => (
            <SelectItem key={value} value={value}>
              {label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

export default function PreferencesSection({
  value,
  onChange,
  disabled = false,
}: {
  value: PreferenceEdits;
  onChange: (value: PreferenceEdits) => void;
  disabled?: boolean;
}) {
  const id = useId();

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor={`${id}-budget-min`}>最低预算（元）</Label>
          <Input
            id={`${id}-budget-min`}
            type="number"
            inputMode="numeric"
            min={0}
            max={10_000_000}
            value={value.budget_min ?? ''}
            onChange={(event) => onChange({ budget_min: event.target.value })}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor={`${id}-budget-max`}>最高预算（元）</Label>
          <Input
            id={`${id}-budget-max`}
            type="number"
            inputMode="numeric"
            min={0}
            max={10_000_000}
            value={value.budget_max ?? ''}
            onChange={(event) => onChange({ budget_max: event.target.value })}
          />
        </div>
        <p className="text-sm text-muted-foreground sm:col-span-2">
          填写的是全体出行者的预算。设置上限后，需要有可核对的费用资料才能生成方案。
        </p>
      </div>
      <ChoiceField
        label="偏好交通方式"
        options={TRANSPORT_MODES}
        value={value.preferred_transport_modes}
        onChange={(modes) => onChange({ preferred_transport_modes: modes })}
        max={12}
        disabled={disabled}
      />
      <ChoiceField
        label="住宿标准"
        options={ACCOMMODATION_LEVELS}
        value={value.accommodation_level}
        onChange={(levels) => onChange({ accommodation_level: levels })}
        max={5}
        disabled={disabled}
      />
      <ChoiceField
        label="活动偏好"
        options={ACTIVITY_PREFERENCES}
        value={value.activity_preferences}
        onChange={(activities) =>
          onChange({ activity_preferences: activities })
        }
        max={20}
        disabled={disabled}
      />
      <ChoiceField
        label="景点偏好"
        options={ATTRACTION_CATEGORIES}
        value={value.attraction_categories}
        onChange={(categories) =>
          onChange({ attraction_categories: categories })
        }
        max={20}
        disabled={disabled}
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <PreferenceSelect
          label="旅行节奏"
          options={TRAVEL_STYLES}
          value={value.travel_style}
          onChange={(style) => onChange({ travel_style: style })}
          disabled={disabled}
        />
        <PreferenceSelect
          label="消费偏好"
          options={BUDGET_PREFERENCES}
          value={value.budget_flexibility}
          onChange={(budget) => onChange({ budget_flexibility: budget })}
          disabled={disabled}
        />
        <PreferenceSelect
          label="出游类型"
          options={GROUP_TRAVEL_PREFERENCES}
          value={value.group_travel_preference}
          onChange={(group) => onChange({ group_travel_preference: group })}
          disabled={disabled}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor={`${id}-diet`}>饮食偏好与限制</Label>
        <Textarea
          id={`${id}-diet`}
          rows={2}
          maxLength={1200}
          value={value.dietary_restrictions ?? ''}
          onChange={(event) =>
            onChange({ dietary_restrictions: event.target.value })
          }
          placeholder="例如素食或食物过敏"
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor={`${id}-custom`}>其他出行需求</Label>
        <Textarea
          id={`${id}-custom`}
          rows={2}
          maxLength={1200}
          value={value.custom_preferences ?? ''}
          onChange={(event) =>
            onChange({ custom_preferences: event.target.value })
          }
          placeholder="例如需要无障碍通行"
        />
      </div>
    </div>
  );
}
