import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  Modal,
  ModalContent,
  ModalHeader,
  ModalBody,
  ModalFooter,
  Button,
  Input,
} from '@heroui/react';
import { Lock } from 'lucide-react';

interface TokenModalProps {
  isOpen: boolean;
  onSubmit: (token: string) => void;
  onCancel: () => void;
}

/** Lightweight token prompt shown when the API answers 401. */
export const TokenModal: React.FC<TokenModalProps> = ({ isOpen, onSubmit, onCancel }) => {
  const { t } = useTranslation();
  const [token, setToken] = useState('');

  const submit = () => {
    const trimmed = token.trim();
    if (!trimmed) return;
    setToken('');
    onSubmit(trimmed);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      submit();
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onCancel}
      placement="center"
      isDismissable={false}
      hideCloseButton
      size="sm"
      classNames={{
        base: 'bg-card border border-zinc-200 dark:border-white/[0.1] rounded-2xl text-ink shadow-xl',
        header: 'border-b border-zinc-200 dark:border-white/[0.08]',
        footer: 'border-t border-zinc-200 dark:border-white/[0.08]',
      }}
    >
      <ModalContent>
        <ModalHeader className="font-bold text-base text-zinc-900 dark:text-white flex items-center gap-2">
          <Lock className="w-4 h-4 text-zinc-500 dark:text-zinc-400" />
          {t('auth.title')}
        </ModalHeader>
        <ModalBody className="space-y-3 py-4 text-xs">
          <p className="text-muted">{t('auth.description')}</p>
          <Input
            autoFocus
            type="password"
            size="sm"
            variant="bordered"
            placeholder={t('auth.placeholder')}
            value={token}
            onValueChange={setToken}
            onKeyDown={handleKeyDown}
            className="font-mono text-xs"
            classNames={{
              inputWrapper:
                'bg-zinc-50 dark:bg-zinc-900/60 border-zinc-200 dark:border-white/[0.08] rounded-xl',
            }}
          />
        </ModalBody>
        <ModalFooter>
          <Button
            size="sm"
            variant="light"
            onPress={onCancel}
            className="text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-white rounded-full text-xs"
          >
            {t('common.cancel')}
          </Button>
          <Button
            size="sm"
            color="primary"
            isDisabled={!token.trim()}
            onPress={submit}
            className="rounded-full text-xs"
          >
            {t('auth.submit')}
          </Button>
        </ModalFooter>
      </ModalContent>
    </Modal>
  );
};
