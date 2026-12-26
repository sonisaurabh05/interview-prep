import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { IconButton, Input } from './ui'

export default function PasswordInput(props) {
  const [visible, setVisible] = useState(false)
  return (
    <div className="relative">
      <Input type={visible ? 'text' : 'password'} className="pr-11" {...props} />
      <IconButton label={visible ? 'Hide password' : 'Show password'} icon={visible ? EyeOff : Eye} onClick={() => setVisible((v) => !v)} className="absolute right-0.5 top-0.5" />
    </div>
  )
}
