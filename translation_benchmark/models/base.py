from abc import ABC, abstractmethod


class TranslationModel(ABC):
    @abstractmethod
    def load(self): ...

    @abstractmethod
    def translate(self, text: str, target_language: str) -> str: ...

    def batch(self, texts, target_language):
        return [(self.translate(t, target_language), False) for t in texts]

    @abstractmethod
    def unload(self): ...
