import torch.nn as nn
import torch.nn.functional as F

from common.severity import (
    CRITICAL_CLASS_IDS,
    WARNING_CLASS_IDS,
    NORMAL_CLASS_IDS,
    MIN_ACTIONABLE_CONFIDENCE,
    get_severity_from_prediction,
)


class FaultClassifier1DCNN(nn.Module):
    """Lightweight 1D CNN for windowed PV/BESS fault classification."""

    def __init__(self, input_channels=8, num_classes=12, sequence_length=50):
        super().__init__()

        self.conv1 = nn.Conv1d(input_channels, 128, kernel_size=7, padding=3)
        self.bn1 = nn.BatchNorm1d(128)
        self.pool1 = nn.MaxPool1d(2)

        self.conv2 = nn.Conv1d(128, 256, kernel_size=5, padding=2)
        self.bn2 = nn.BatchNorm1d(256)
        self.pool2 = nn.MaxPool1d(2)

        self.conv3 = nn.Conv1d(256, 512, kernel_size=3, padding=1)
        self.bn3 = nn.BatchNorm1d(512)
        self.pool3 = nn.AdaptiveAvgPool1d(1)

        self.fc1 = nn.Linear(512, 256)
        self.dropout1 = nn.Dropout(0.4)
        self.fc2 = nn.Linear(256, num_classes)

    def forward(self, x):
        x = F.relu(self.bn1(self.conv1(x)))
        x = self.pool1(x)

        x = F.relu(self.bn2(self.conv2(x)))
        x = self.pool2(x)

        x = F.relu(self.bn3(self.conv3(x)))
        x = self.pool3(x)

        x = x.view(x.size(0), -1)
        x = F.relu(self.fc1(x))
        x = self.dropout1(x)
        return self.fc2(x)

