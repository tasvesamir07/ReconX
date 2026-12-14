"use client";

import PhoneInput from "react-phone-number-input";
import "react-phone-number-input/style.css";

interface CountryPhoneInputProps {
  id?: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  className?: string;
}

export function CountryPhoneInput({
  id,
  value,
  onChange,
  placeholder = "Enter phone number",
  className = "",
}: CountryPhoneInputProps) {
  return (
    <PhoneInput
      id={id}
      international
      defaultCountry="BD"
      countryCallingCodeEditable={false}
      value={value || undefined}
      onChange={(val) => onChange(val || "")}
      placeholder={placeholder}
      className={`reconx-phone-input ${className}`}
    />
  );
}
