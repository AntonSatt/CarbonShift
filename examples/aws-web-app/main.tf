terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "eu-central-1"
}

resource "aws_instance" "web" {
  ami           = "ami-0c55b159cbfafe1f0"
  instance_type = "t3.medium"

  root_block_device {
    volume_size = 20
  }

  tags = {
    Name = "web-server"
  }
}

resource "aws_db_instance" "main" {
  identifier        = "app-db"
  instance_class    = "db.t3.medium"
  allocated_storage = 50
  storage_type      = "gp2"
  engine            = "postgres"
  engine_version    = "15"
  username          = "appuser"
  password          = "changeme"

  skip_final_snapshot = true
}

resource "aws_s3_bucket" "assets" {
  bucket = "my-app-assets"
}
