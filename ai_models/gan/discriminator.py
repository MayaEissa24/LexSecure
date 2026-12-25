from torch import nn


def conv_layer(in_channels, out_channels, stride):
    return nn.Sequential(
        nn.Conv2d(
            in_channels, out_channels, kernel_size=3, stride=stride, padding=1
        ),
        nn.LeakyReLU(0.2),
    )


class Discriminator(nn.Module):
    def __init__(self, hidden_size=32):
        super().__init__()
        self.features = nn.Sequential(
            conv_layer(3, hidden_size, stride=1),
            conv_layer(hidden_size, hidden_size * 2, stride=2),
            conv_layer(hidden_size * 2, hidden_size * 4, stride=2),
            conv_layer(hidden_size * 4, hidden_size * 4, stride=2),
        )
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(hidden_size * 4, 1)

    def forward(self, image):
        x = self.features(image)
        x = self.pool(x).flatten(start_dim=1)
        return self.classifier(x)